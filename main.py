from fastapi import FastAPI
from contextlib import asynccontextmanager
from database.connection import create_pool, close_pool
from routers.ai import router as ai_router
from routers.diseases import router as diseases_router
from routers.organs import router as organs_router
from routers.edges import router as edges_router
from config import get_settings


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_pool()
    print("✅ Database pool created")
    yield
    await close_pool()
    print("🔴 Database pool closed")


app = FastAPI(
    title="Comorbidity Network API",
    version="1.0.0",
    lifespan=lifespan,
    redirect_slashes=False
)

app.include_router(ai_router)
app.include_router(diseases_router)
app.include_router(organs_router)
app.include_router(edges_router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}