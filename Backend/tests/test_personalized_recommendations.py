import hashlib
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from io import BytesIO
from urllib.error import URLError
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.ml.recommendation import outfit_recommender as recommender
from app.ml.recommendation import product_image_search


class _Model:
    def to(self, _device):
        return self

    def eval(self):
        return self


class PersonalizedRecommendationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
        )
        self.session_local_patcher = patch.object(
            product_image_search,
            "SessionLocal",
            self.session_factory,
        )
        self.session_local_patcher.start()

    def tearDown(self):
        self.session_local_patcher.stop()
        self.engine.dispose()

    def test_external_product_pairs_are_scored_and_refresh_avoids_saved_pairs(self):
        queries = []
        scored_items = []

        def search_product(item):
            query = recommender.build_search_query(item)
            queries.append(query.lower())
            category = item["category"]
            color = item.get("color") or "black"
            slug = category.replace(" ", "-")
            image_id = hashlib.sha256(query.encode("utf-8")).hexdigest()[:12]
            return [{
                "title": f"{color} {item['name']} product",
                "thumbnail_url": (
                    f"https://encrypted-tbn0.gstatic.com/{slug}-{image_id}.jpg"
                ),
                "image_url": (
                    f"https://encrypted-tbn0.gstatic.com/{slug}-{image_id}.jpg"
                ),
                "source_url": f"https://shop.example/{slug}/{image_id}",
                "source": "Example shop",
            }]

        def score(items, _embeddings, _colors, _model):
            scored_items.append([item["id"] for item in items])
            return 0.81

        wardrobe = [{
            "id": 601,
            "name": "Blue denim jacket",
            "category": "Jacket",
            "color": "blue",
            "pattern": "solid",
            "season": "autumn",
            "image_url": "https://wardrobe.invalid/private-upload.jpg",
        }]
        preferences = {
            "styles": ["minimalist"],
            "colours": ["black"],
            "occasion": "casual",
        }

        recommender._previous_recommendations.clear()
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(
                    recommender, "search_product_images", side_effect=search_product
                ))
                stack.enter_context(patch.object(
                    recommender,
                    "load_model_v2",
                    return_value=(_Model(), {"epoch": 7}),
                ))
                stack.enter_context(patch.object(
                    recommender,
                    "load_recommendation_models",
                    return_value=(None, None, "cpu"),
                ))
                stack.enter_context(patch.object(
                    recommender,
                    "cached_item_features",
                    return_value=("embedding", "color-features"),
                ))
                stack.enter_context(patch.object(
                    recommender, "score_outfit", side_effect=score
                ))

                first = recommender.recommend_personalized_products(
                    wardrobe,
                    52,
                    "female",
                    preferences,
                    top_k=2,
                    fashion_context="streetwear",
                )
                first_signatures = [
                    item["saved_signature"] for item in first["recommendations"]
                ]
                refreshed = recommender.recommend_personalized_products(
                    wardrobe,
                    52,
                    "female",
                    preferences,
                    top_k=2,
                    saved_signatures=first_signatures,
                    fashion_context="streetwear",
                )
                college = recommender.recommend_personalized_products(
                    wardrobe,
                    52,
                    "female",
                    preferences,
                    top_k=2,
                    fashion_context="college_wear",
                )

        finally:
            recommender._previous_recommendations.clear()

        self.assertEqual(
            {section["id"] for section in first["recommendation_sections"]},
            {"complete_wardrobe", "discover_style"},
        )
        self.assertTrue(first["recommendations"])
        self.assertEqual(first["fashion_context"], "streetwear")
        self.assertEqual(college["fashion_context"], "college_wear")
        self.assertTrue(any(
            "black" in query
            and "women's womenswear" in query
            and "streetwear" in query
            and "minimalist" in query
            for query in queries
        ))
        self.assertTrue(any("college wear" in query for query in queries))

        image_urls = []
        for recommendation in first["recommendations"]:
            self.assertEqual(len(recommendation["items"]), 2)
            category_groups = {
                recommender.map_category(item["category"])
                for item in recommendation["items"]
            }
            self.assertIn(
                frozenset(category_groups),
                recommender.COMPATIBLE_CATEGORY_GROUPS,
            )
            for item in recommendation["items"]:
                self.assertNotIn("image_url", item)
                self.assertEqual(len(item["external_images"]), 1)
                image_urls.append(item["external_images"][0]["image_url"])
                self.assertTrue(
                    item["external_images"][0]["source_url"].startswith(
                        "https://shop.example/"
                    )
                )
        self.assertEqual(len(image_urls), len(set(image_urls)))

        self.assertTrue(scored_items)
        self.assertTrue(all(
            len(items) == 2 and "601" not in items
            for items in scored_items
        ))
        self.assertFalse({
            item["saved_signature"]
            for item in refreshed["recommendations"]
        }.intersection(first_signatures))

    def test_serpapi_uses_one_linked_image_and_caches_success(self):
        payload = {
            "images_results": [
                {
                    "original": "https://images.example/item-one.jpg",
                    "thumbnail": "https://thumbs.example/item-one.jpg",
                    "title": "Black oversized T-shirt",
                    "link": "https://shop.example/item-one",
                    "source": "Example shop",
                },
                {
                    "original": "https://images.example/item-two.jpg",
                    "thumbnail": "https://thumbs.example/item-two.jpg",
                    "title": "Another black T-shirt",
                    "link": "https://shop.example/item-two",
                    "source": "Example shop",
                },
            ],
        }

        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}):
            with patch.object(
                product_image_search,
                "urlopen",
                return_value=BytesIO(json.dumps(payload).encode("utf-8")),
            ) as request:
                first = product_image_search.search_product_images({
                    "name": "oversized T-shirt",
                    "style": "streetwear",
                    "category": "t-shirt",
                    "color": "black",
                })
                second = product_image_search.search_product_images({
                    "name": "oversized T-shirt",
                    "style": "streetwear",
                    "category": "t-shirt",
                    "color": "black",
                })

        self.assertEqual(len(first), 2)
        self.assertEqual(first, second)
        self.assertEqual(
            first[0]["source_url"],
            "https://shop.example/item-one",
        )
        request.assert_called_once()

    def test_serpapi_failure_returns_no_products_and_is_cached(self):
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}):
            with patch.object(
                product_image_search,
                "urlopen",
                side_effect=URLError("offline"),
            ) as request:
                result = product_image_search.search_product_images({
                    "name": "college sweatshirt",
                    "category": "sweatshirt",
                    "style": "college wear",
                })
                retry = product_image_search.search_product_images({
                    "name": "college sweatshirt",
                    "category": "sweatshirt",
                    "style": "college wear",
                })

        self.assertEqual(result, [])
        self.assertEqual(retry, [])
        request.assert_called_once()

    def test_concurrent_same_query_fetches_once_and_persists_results(self):
        payload = {
            "images_results": [{
                "original": "https://images.example/concurrent.jpg",
                "thumbnail": "https://thumbs.example/concurrent.jpg",
                "title": "College sweatshirt",
                "link": "https://shop.example/concurrent",
                "source": "Example shop",
            }],
        }
        product = {
            "name": "concurrency-check sweatshirt",
            "category": "sweatshirt",
            "style": "college wear",
        }

        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}):
            with patch.object(
                product_image_search,
                "urlopen",
                return_value=BytesIO(json.dumps(payload).encode("utf-8")),
            ) as request:
                with ThreadPoolExecutor(max_workers=2) as executor:
                    results = list(executor.map(
                        product_image_search.search_product_images,
                        [product, product],
                    ))

                persisted_results = (
                    product_image_search.search_product_images(product)
                )

        self.assertEqual(results[0], results[1])
        self.assertEqual(persisted_results, results[0])
        request.assert_called_once()
        query = product_image_search.build_search_query(product)
        db = self.session_factory()
        try:
            cached_rows = db.query(
                product_image_search.ImageSearchCache
            ).filter_by(
                query_hash=product_image_search._cache_key(query)
            ).all()
            self.assertEqual(len(cached_rows), 1)
        finally:
            db.close()

    def test_timeout_returns_empty_and_uses_configured_bound(self):
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "test-key"}):
            with patch.object(
                product_image_search,
                "urlopen",
                side_effect=TimeoutError(),
            ) as request:
                result = product_image_search.search_product_images({
                    "name": "timeout-check sneaker",
                    "category": "sneakers",
                })

        self.assertEqual(result, [])
        self.assertEqual(product_image_search.SERPAPI_TIMEOUT_SECONDS, 25)
        self.assertEqual(request.call_args.kwargs["timeout"], 25)


if __name__ == "__main__":
    unittest.main()
