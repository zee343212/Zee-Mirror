import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.utils.auth import rate_limit


@pytest.fixture
def mock_message():
    msg = MagicMock()
    msg.from_user.id = 12345
    msg.reply_text = AsyncMock()
    return msg


@pytest.fixture
def mock_client():
    return MagicMock()


@pytest.mark.asyncio
async def test_rate_limit_allows_normal(mock_client, mock_message):
    func = AsyncMock()
    wrapped = rate_limit(func)
    with patch("bot.utils.auth._rate_limit_buckets", new_callable=dict):
        from bot.utils.auth import _rate_limit_buckets
        _rate_limit_buckets[12345] = []
        await wrapped(mock_client, mock_message)
        func.assert_awaited_once_with(mock_client, mock_message)


@pytest.mark.asyncio
async def test_rate_limit_blocks_excess(mock_client, mock_message):
    func = AsyncMock()
    wrapped = rate_limit(func)
    with patch("bot.utils.auth.RATE_LIMIT_MAX", 2):
        with patch("bot.utils.auth._rate_limit_buckets", new_callable=dict):
            from bot.utils.auth import _rate_limit_buckets
            now = time.time()
            bucket = [now - 1, now - 2]
            _rate_limit_buckets[12345] = bucket
            await wrapped(mock_client, mock_message)
            mock_message.reply_text.assert_awaited_once()
            func.assert_not_awaited()


@pytest.mark.asyncio
async def test_rate_limit_skips_owner(mock_client, mock_message):
    mock_message.from_user.id = 99999
    func = AsyncMock()
    wrapped = rate_limit(func)
    with patch("bot.utils.auth.OWNER_ID", 99999):
        await wrapped(mock_client, mock_message)
        func.assert_awaited_once_with(mock_client, mock_message)
