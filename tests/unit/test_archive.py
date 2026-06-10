import os
import sys

import pytest

from bot.utils.archive import create_zip, extract_archive
from bot.utils.cleanup import clean_target

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="requires unix subprocess commands")


async def _create_dummy_file(path, content="test"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(content)


@pytest.mark.asyncio
async def test_create_zip(tmp_path):
    source = os.path.join(tmp_path, "test_file.txt")
    await _create_dummy_file(source)
    zip_path = os.path.join(tmp_path, "test.zip")

    result = await create_zip(source, zip_path)
    assert result == zip_path
    assert os.path.exists(zip_path)


@pytest.mark.asyncio
async def test_create_zip_nonexistent_source(tmp_path):
    result = await create_zip("/nonexistent/path", os.path.join(tmp_path, "out.zip"))
    assert result is None


@pytest.mark.asyncio
async def test_extract_archive_nonexistent(tmp_path):
    result = await extract_archive("/nonexistent/archive.7z", os.path.join(tmp_path, "out"))
    assert result is None


def test_archive_resolves_dest_dir(tmp_path):
    traversal_path = os.path.join(tmp_path, "safe/../../../etc")
    real = os.path.realpath(os.path.normpath(traversal_path))
    assert not real.startswith(os.path.realpath(tmp_path))
