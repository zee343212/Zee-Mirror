import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from bot.utils.auth import authorized_only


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
@patch("bot.utils.auth.get_db")
async def test_authorized_only_owner(mock_get_db, mock_client, mock_message):
    with patch("bot.utils.auth.OWNER_ID", 12345):
        func = AsyncMock()
        wrapped = authorized_only(func)
        await wrapped(mock_client, mock_message)
        func.assert_awaited_once_with(mock_client, mock_message)


@pytest.mark.asyncio
@patch("bot.utils.auth.get_db")
async def test_authorized_only_denied(mock_get_db, mock_client, mock_message):
    with patch("bot.utils.auth.OWNER_ID", 99999):
        mock_db = MagicMock()
        mock_query = MagicMock()
        mock_filter = MagicMock()
        mock_db.query.return_value.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        mock_get_db.return_value = iter([mock_db])

        func = AsyncMock()
        wrapped = authorized_only(func)
        await wrapped(mock_client, mock_message)

        mock_message.reply_text.assert_awaited_once()
        func.assert_not_awaited()
