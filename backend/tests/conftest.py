import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool

import app.database
from app.database import Base, get_db
from app.main import app as fastapi_app
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB, UUID

@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"

@compiles(UUID, "sqlite")
def compile_uuid_sqlite(element, compiler, **kw):
    return "VARCHAR(36)"


# 1. Create in-memory async SQLite engine for clean test isolation
test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Override get_db dependency generator
async def override_get_db():
    async with TestAsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# Apply overrides globally to the app and database module
fastapi_app.dependency_overrides[get_db] = override_get_db
app.database.engine = test_engine
app.database.AsyncSessionLocal = TestAsyncSessionLocal

@pytest_asyncio.fixture(autouse=True, scope="function")
async def setup_test_db():
    """Automatically create all tables before every test and drop them after."""
    from sqlalchemy import text
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if column.server_default is not None:
                arg_str = str(column.server_default.arg)
                if '::jsonb' in arg_str:
                    new_arg = arg_str.replace('::jsonb', '')
                    column.server_default.arg = text(new_arg)
                elif 'gen_random_uuid()' in arg_str:
                    column.server_default = None
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
