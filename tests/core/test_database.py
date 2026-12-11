from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.core.database import AsyncSessionLocal, Base, engine, get_db


def test_base_is_declarative_base():
    assert issubclass(Base, DeclarativeBase)
    assert Base.metadata is not None


def test_engine_uses_asyncpg_driver():
    assert engine.url.drivername == "postgresql+asyncpg"
    assert engine.url.database == "ecommerce"


async def test_get_db_yields_session_and_closes_it():
    generator = get_db()
    session = await anext(generator)

    assert isinstance(session, AsyncSession)

    await generator.aclose()

    assert session.sync_session.in_transaction() is False


async def test_session_can_query_real_database():
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1
