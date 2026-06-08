"""Точка входу FastAPI: middleware, маршрути, lifespan."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi import _rate_limit_exceeded_handler

from app.database import Base, engine
from app.limiter import limiter
from app.routers import auth, contacts


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Створює таблиці БД при старті застосунку."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Contacts API",
    description=(
        "REST API для зберігання та управління контактами. "
        "Підтримує аутентифікацію JWT, CRUD, пошук та дні народження на найближчі 7 днів."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(contacts.router)
app.include_router(auth.router)


@app.get("/", tags=["root"])
def root():
    """Кореневий маршрут з посиланнями на документацію API."""
    return {
        "message": "Contacts API",
        "docs": "/docs",
        "redoc": "/redoc",
    }
