import asyncio
import os

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from bot.database.models import Base
from bot.database.session import SessionLocal


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=SessionLocal.kw['bind'])
    yield
    Base.metadata.drop_all(bind=SessionLocal.kw['bind'])
