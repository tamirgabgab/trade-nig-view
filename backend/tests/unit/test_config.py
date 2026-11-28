from __future__ import annotations

import pytest

from tests.conftest import IsolatedSettings


def test_cors_origins_accept_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHARTLAB_CORS_ORIGINS", "http://localhost:5173, http://127.0.0.1:5173")

    settings = IsolatedSettings()

    assert settings.chartlab_cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_offline_flag_parses_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OFFLINE", "1")

    assert IsolatedSettings().offline is True


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_alpaca_keys_mean_no_key(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("ALPACA_API_KEY_ID", value)  # as written by .env.example
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", value)

    settings = IsolatedSettings()

    assert settings.alpaca_api_key_id is None
    assert settings.alpaca_api_secret_key is None


def test_alpaca_keys_never_show_in_the_settings_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKSENTINELKEYID")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "sentinel-secret-value")

    settings = IsolatedSettings()

    assert settings.alpaca_api_secret_key is not None
    assert settings.alpaca_api_secret_key.get_secret_value() == "sentinel-secret-value"
    for text in (repr(settings), str(settings), settings.model_dump_json()):
        assert "PKSENTINELKEYID" not in text
        assert "sentinel-secret-value" not in text
