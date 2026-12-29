import unittest
from contextlib import ExitStack
from unittest.mock import patch

from app.ml.recommendation import outfit_recommender as recommender


class _Model:
    def to(self, _device):
        return self

    def eval(self):
        return self


class PersonalizedRecommendationTests(unittest.TestCase):
    def test_external_product_pairs_are_scored_and_refresh_avoids_saved_pairs(self):
        queries = []
        scored_items = []

        def search_product(item):
            queries.append(recommender.build_search_query(item).lower())
            category = item["category"]
            color = item.get("color") or "black"
            slug = category.replace(" ", "-")
            return [{
                "title": f"{color} {category} product",
                "thumbnail_url": (
                    f"https://encrypted-tbn0.gstatic.com/{slug}.jpg"
                ),
                "image_url": (
                    f"https://encrypted-tbn0.gstatic.com/{slug}.jpg"
                ),
                "source_url": f"https://shop.example/{slug}/{color}",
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
                    wardrobe, 52, "female", preferences, top_k=2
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
                )

        finally:
            recommender._previous_recommendations.clear()

        self.assertEqual(
            {section["id"] for section in first["recommendation_sections"]},
            {"complete_wardrobe", "discover_style"},
        )
        self.assertTrue(first["recommendations"])
        self.assertTrue(any(
            "black" in query
            and "women's womenswear" in query
            and "minimalist" in query
            for query in queries
        ))

        for recommendation in first["recommendations"]:
            self.assertEqual(len(recommendation["items"]), 2)
            for item in recommendation["items"]:
                self.assertNotIn("image_url", item)
                self.assertEqual(len(item["external_images"]), 1)
                self.assertTrue(
                    item["external_images"][0]["source_url"].startswith(
                        "https://shop.example/"
                    )
                )

        self.assertTrue(scored_items)
        self.assertTrue(all(
            len(items) == 2 and "601" not in items
            for items in scored_items
        ))
        self.assertFalse({
            item["saved_signature"]
            for item in refreshed["recommendations"]
        }.intersection(first_signatures))


if __name__ == "__main__":
    unittest.main()
