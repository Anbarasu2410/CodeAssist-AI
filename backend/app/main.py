from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.db.mongo import connect_mongo, disconnect_mongo
from app.db.redis_client import init_redis, close_redis
from app.api import repo, chat, search, analyze


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_mongo()
    await init_redis()
    yield
    await disconnect_mongo()
    await close_redis()


app = FastAPI(
    title="AI Codebase Assistant",
    description="Production-grade RAG + Agentic AI for code understanding",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(repo.router, prefix="/api", tags=["Repository"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(search.router, prefix="/api", tags=["Search"])
app.include_router(analyze.router, prefix="/api", tags=["Analyze"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}
