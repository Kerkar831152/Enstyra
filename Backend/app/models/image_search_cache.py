from sqlalchemy import DateTime, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class ImageSearchCache(Base):
    __tablename__ = "image_search_cache"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    query_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )
    search_query: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    results_json: Mapped[list] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
