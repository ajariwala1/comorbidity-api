import aiomysql
from typing import Optional
from config import get_settings

settings = get_settings()

_pool: Optional[aiomysql.Pool] = None


async def create_pool() -> None:
    global _pool
    _pool = await aiomysql.create_pool(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        db=settings.DB_NAME,
        charset="utf8mb4",
        autocommit=True,
        minsize=5,
        maxsize=20,
        cursorclass=aiomysql.DictCursor,
    )


async def close_pool() -> None:
    global _pool
    if _pool:
        _pool.close()
        await _pool.wait_closed()
        _pool = None


def get_pool() -> aiomysql.Pool:
    if _pool is None:
        raise RuntimeError("Database pool is not initialized. Call create_pool() first.")
    return _pool


async def get_connection():
    pool = get_pool()
    async with pool.acquire() as conn:
        yield conn