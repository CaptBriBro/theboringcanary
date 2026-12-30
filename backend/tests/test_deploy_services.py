"""Opt-in integration tests. Use only a disposable PostgreSQL database and Redis."""
import os, asyncio, uuid
import pytest
from sqlalchemy import create_engine
from app.deploy import migrate, schema_current, seed
from sqlalchemy.orm import sessionmaker
from app.hardening import RedisLimiter, Rule

def test_postgres():
    url=os.getenv('CANARY_TEST_POSTGRES')
    if not url: pytest.skip('No PostgreSQL test service')
    engine=create_engine(url); migrate(engine); seed(sessionmaker(engine));migrate(engine)
    with engine.connect() as conn: assert schema_current(conn)
    engine.dispose()

def test_redis():
    url=os.getenv('CANARY_TEST_REDIS')
    if not url: pytest.skip('No Redis test service')
    async def run():
        a,b=RedisLimiter(url),RedisLimiter(url); key=uuid.uuid4().hex; rule=Rule('integration',2)
        try:
            assert await a.ping();assert await a.allow(key,rule);assert await b.allow(key,rule);assert not await a.allow(key,rule)
        finally: await a.close();await b.close()
    asyncio.run(run())
