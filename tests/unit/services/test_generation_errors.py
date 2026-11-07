import pytest
from langchain_google_genai.chat_models import GoogleRateLimitError
from src.exceptions import GeminiException
from src.services.gemini.client import generation_error


@pytest.mark.parametrize(
    "error", [GoogleRateLimitError("secret URL and token"), GeminiException("secret URL and token", provider_status=429)]
)
def test_rate_limit_classification_survives_provider_and_application_wrappers(error):
    result = generation_error(error)
    assert result.provider_status == 429
    assert str(result) == "Generation service unavailable"
    assert "secret" not in str(result)


def test_unknown_failure_does_not_invent_rate_limit_status(caplog):
    result = generation_error(ValueError("secret prompt or response"))
    assert result.provider_status is None
    assert "ValueError" in caplog.text
    assert "secret" not in caplog.text
