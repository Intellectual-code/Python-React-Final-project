from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from config import cfg
from models import Base, Category, SessionFactory, engine
from routers.graphql import router as graphql_router
from routers.sse import router as sse_router

DEFAULT_CATEGORIES = (
    "Антиквариат",
    "Живопись и графика",
    "Коллекционные монеты",
    "Электроника",
    "Бытовая техника",
    "Мебель",
    "Книги и печатная продукция",
    "Винил и музыка",
    "Фото и оптика",
    "Часы и украшения",
    "Спорт и туризм",
    "Игрушки и коллекционные модели",
    "Транспорт",
    "Недвижимость",
    "Разное",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionFactory() as db:
        existing = set(db.scalars(select(Category.name)).all())
        missing = [
            Category(name=name)
            for name in DEFAULT_CATEGORIES
            if name not in existing
        ]
        if missing:
            db.add_all(missing)
            db.commit()
    yield


app = FastAPI(
    title="Online Auction API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
async def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(graphql_router, prefix="/graphql")
app.include_router(sse_router)