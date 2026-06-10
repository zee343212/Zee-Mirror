import asyncio
import os

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

os.environ["DATABASE_URL"] = "sqlite:///:memory:"  # noqa: E402

import pytest  # noqa: E402

from bot.database.models import Base  # noqa: E402
from bot.database.session import SessionLocal  # noqa: E402


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=SessionLocal.kw['bind'])
    yield
    Base.metadata.drop_all(bind=SessionLocal.kw['bind'])
