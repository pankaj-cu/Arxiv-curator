"""Report only credential presence, never secret values."""
from src.config import get_settings
settings = get_settings()
for name, value in (("GEMINI_API_KEY", settings.gemini_api_key), ("JINA_API_KEY", settings.jina_api_key), ("TELEGRAM__BOT_TOKEN", settings.telegram.bot_token)):
    print(f"{name}: {'configured' if value else 'missing'}")
