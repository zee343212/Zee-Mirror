


def test_validate_config_ok(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "12345:abcde")
    monkeypatch.setenv("API_ID", "12345")
    monkeypatch.setenv("API_HASH", "abcdef12345")
    monkeypatch.setenv("OWNER_ID", "7693566019")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "6800")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    assert errors == [], f"Expected no config errors, got: {errors}"


def test_validate_config_missing_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "")
    monkeypatch.setenv("API_ID", "12345")
    monkeypatch.setenv("API_HASH", "abcdef")
    monkeypatch.setenv("OWNER_ID", "123")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "6800")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    assert any("BOT_TOKEN" in e for e in errors)


def test_validate_config_invalid_api_id(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123:abc")
    monkeypatch.setenv("API_ID", "0")
    monkeypatch.setenv("API_HASH", "abcdef")
    monkeypatch.setenv("OWNER_ID", "123")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "6800")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    assert any("API_ID" in e for e in errors)


def test_validate_config_invalid_owner_id(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123:abc")
    monkeypatch.setenv("API_ID", "12345")
    monkeypatch.setenv("API_HASH", "abcdef")
    monkeypatch.setenv("OWNER_ID", "0")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "6800")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    assert any("OWNER_ID" in e for e in errors)


def test_validate_config_invalid_aria2c_port(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123:abc")
    monkeypatch.setenv("API_ID", "12345")
    monkeypatch.setenv("API_HASH", "abcdef")
    monkeypatch.setenv("OWNER_ID", "123")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "99999")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    assert any("ARIA2C_PORT" in e for e in errors)


def test_validate_config_rejects_bad_token_format(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "notavalidtoken")
    monkeypatch.setenv("API_ID", "12345")
    monkeypatch.setenv("API_HASH", "abcdef")
    monkeypatch.setenv("OWNER_ID", "123")
    monkeypatch.setenv("ARIA2C_HOST", "aria2c")
    monkeypatch.setenv("ARIA2C_PORT", "6800")

    from importlib import reload

    import bot.config
    reload(bot.config)

    errors = bot.config.validate_config()
    token_errors = [e for e in errors if "BOT_TOKEN" in e]
    assert len(token_errors) >= 1
