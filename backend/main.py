# main.py
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from config import settings
from database import Base, engine, SessionLocal
from models import User, Category, Lot
from schema import schema
from routers.ws import router as ws_router
from services.auction import auction
from utils import utcnow


def seed():
    with SessionLocal() as s:
        if s.query(User).count() == 0:
            s.add_all([User(username="alice"), User(username="bob"), User(username="carol")])
            s.add_all([Category(name="Электроника"), Category(name="Искусство"),
                       Category(name="Книги")])
            s.commit()
        if s.query(Lot).count() == 0:
            s.add(Lot(title="Винтажная камера", description="Плёночная, рабочее состояние",
                      category_id=1, seller_id=1, start_price=100, current_price=100,
                      min_step=10, ends_at=utcnow() + timedelta(minutes=10)))
            s.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    seed()
    task = asyncio.create_task(auction.finisher_loop())
    yield
    task.cancel()


app = FastAPI(title="Online Auction", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,   # из .env
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ws_router)
app.include_router(GraphQLRouter(schema), prefix="/graphql")