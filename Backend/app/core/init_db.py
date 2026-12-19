from app.core.database import Base, engine
from app.models import User, ClothingItem


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("ENSTYRA database tables created successfully!")


if __name__ == "__main__":
    create_tables()