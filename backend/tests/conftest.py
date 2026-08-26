import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./.test.sqlite3"
os.environ["AUTO_INGEST"] = "false"
os.environ["LLM_PROVIDER"] = "ollama"

import pytest_asyncio

from app.database import SessionFactory, engine
from app.models import Base


@pytest_asyncio.fixture(autouse=True)
async def clean_database():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture
async def db_session():
    async with SessionFactory() as session:
        yield session
