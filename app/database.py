"""Підключення до БД та сесія SQLAlchemy."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Базовий клас для ORM-моделей."""


def get_db():
    """Генератор сесії БД для залежностей FastAPI."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
