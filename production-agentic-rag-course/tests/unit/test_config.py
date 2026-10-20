from src.config import Settings


def test_gemini_configuration_from_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    settings = Settings()
    assert settings.gemini_model == "gemini-test"
    assert settings.gemini_api_key == "test-key"
    assert settings.gemini_timeout > 0


def test_database_validation():
    import pytest
    with pytest.raises(ValueError):
        Settings(postgres_database_url="sqlite:///example.db")
