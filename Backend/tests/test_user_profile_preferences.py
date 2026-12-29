import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.clothing import router as clothing_router
from app.api.routes.users import router as users_router
from app.core.database import Base, get_db


class UserProfilePreferenceTests(unittest.TestCase):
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
        self.app = FastAPI()
        self.app.include_router(users_router)
        self.app.include_router(clothing_router)

        def override_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_db
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def _register_and_login(self, email):
        registered = self.client.post("/users/register", json={
            "name": "Test Shopper",
            "email": email,
            "password": "test-profile-password",
        })
        self.assertEqual(registered.status_code, 201, registered.text)
        self.assertIsNone(registered.json()["gender"])

        login = self.client.post("/users/login", json={
            "email": email,
            "password": "test-profile-password",
        })
        self.assertEqual(login.status_code, 200, login.text)
        return {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

    def test_profile_update_and_recommendation_context_are_authenticated(self):
        headers = self._register_and_login("profile-owner@example.com")
        updated = self.client.patch("/users/me", headers=headers, json={
            "gender": "prefer_not_to_say",
            "style_preferences": {
                "styles": ["Minimal"],
                "colours": ["Black"],
                "occasion": "Time off and weekends",
                "fashion_context": "college_wear",
            },
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["gender"], "prefer_not_to_say")
        self.assertEqual(
            updated.json()["style_preferences"]["fashion_context"],
            "college_wear",
        )

        profile = self.client.get("/users/me", headers=headers)
        self.assertEqual(profile.status_code, 200, profile.text)
        self.assertEqual(profile.json()["gender"], "prefer_not_to_say")
        self.assertEqual(
            profile.json()["style_preferences"]["styles"],
            ["Minimal"],
        )

        with patch(
            "app.api.routes.clothing.recommend_personalized_products",
            return_value={
                "recommendations": [],
                "recommendation_sections": [],
            },
        ) as recommend:
            response = self.client.get(
                "/clothing/recommendations",
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(
                recommend.call_args.kwargs["fashion_context"],
                "college_wear",
            )
            self.assertEqual(recommend.call_args.kwargs["gender"], "prefer_not_to_say")

            response = self.client.get(
                "/clothing/recommendations?fashion_context=streetwear",
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(
                recommend.call_args.kwargs["fashion_context"],
                "streetwear",
            )

        invalid_context = self.client.get(
            "/clothing/recommendations?fashion_context=formalwear",
            headers=headers,
        )
        self.assertEqual(invalid_context.status_code, 422)

        invalid_gender = self.client.patch(
            "/users/me",
            headers=headers,
            json={"gender": "unsupported"},
        )
        self.assertEqual(invalid_gender.status_code, 422)

        other_headers = self._register_and_login("another-user@example.com")
        other_update = self.client.patch(
            "/users/me",
            headers=other_headers,
            json={"gender": "male"},
        )
        self.assertEqual(other_update.status_code, 200, other_update.text)
        profile = self.client.get("/users/me", headers=headers)
        self.assertEqual(profile.json()["gender"], "prefer_not_to_say")


if __name__ == "__main__":
    unittest.main()
