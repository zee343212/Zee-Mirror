from bot.utils.aria2 import validate_url


def test_validate_url_http():
    assert validate_url("http://example.com/file.zip")


def test_validate_url_https():
    assert validate_url("https://example.com/file.zip")


def test_validate_url_magnet():
    assert validate_url("magnet:?xt=urn:btih:...")


def test_validate_url_torrent():
    assert validate_url("torrent:file.torrent")


def test_validate_url_invalid():
    assert not validate_url("")
    assert not validate_url("not a url")
    assert not validate_url("ftp://invalid")
    assert not validate_url("file://local")
