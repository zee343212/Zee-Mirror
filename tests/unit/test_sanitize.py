from bot.utils.aria2 import sanitize_url, validate_url


def test_validate_url_http():
    assert validate_url("http://example.com/file.zip") is True


def test_validate_url_https():
    assert validate_url("https://example.com/file.zip") is True


def test_validate_url_magnet():
    assert validate_url("magnet:?xt=urn:btih:abc123") is True


def test_validate_url_torrent():
    assert validate_url("torrent:http://example.com/file.torrent") is True


def test_validate_url_invalid():
    assert validate_url("ftp://example.com") is False
    assert validate_url("not-a-url") is False
    assert validate_url("") is False


def test_sanitize_url_normal():
    assert sanitize_url("  https://example.com/f  ile.zip  ") == "https://example.com/f%20%20ile.zip"


def test_sanitize_url_path_traversal():
    assert sanitize_url("https://example.com/../../etc/passwd") == ""
    assert sanitize_url("https://example.com/..\\..\\windows\\system32") == ""
