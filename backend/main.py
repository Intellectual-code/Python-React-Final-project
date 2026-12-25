from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from config import CORS_ORIGINS
from models import Base, Category, SessionLocal, engine
from routers import graphql, sse


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.scalar(select(Category)):
            db.add_all(Category(name=n) for n in ["Антиквариат", "Электроника", "Искусство", "Книги", "Разное"])
            db.commit()
    yield


app = FastAPI(title="Онлайн-аукцион", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
app.include_router(graphql.router, prefix="/graphql")
app.include_router(sse.router)
