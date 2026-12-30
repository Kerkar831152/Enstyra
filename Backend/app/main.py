from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.health import router as health_router
from app.api.routes.users import router as users_router
from app.api.routes.clothing import router as clothing_router
from app.core.database import Base, engine
import app.models  # noqa: F401 - ensure SQLAlchemy models are registered


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    version=settings.APP_VERSION,
    debug=settings.DEBUG
)

# Allow requests from the local Vite frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to ENSTYRA",
        "status": "running"
    }


app.include_router(health_router)
app.include_router(users_router)
app.include_router(clothing_router)


@app.on_event("startup")
def create_missing_application_tables():
    # create_all is additive; it does not reset or delete existing records.
    Base.metadata.create_all(bind=engine)