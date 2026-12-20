
from fastapi import FastAPI

from app.core.config import settings
from app.api.routes.health import router as health_router
from app.api.routes.users import router as users_router
from app.api.routes.clothing import router as clothing_router


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_DESCRIPTION,
    version=settings.APP_VERSION,
    debug=settings.DEBUG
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
