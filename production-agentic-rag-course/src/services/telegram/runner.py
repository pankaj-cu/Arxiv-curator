"""One Telegram poller, independent of the number of API worker processes."""
import asyncio
import logging
import signal

from src.config import get_settings
from src.services.telegram.bot import TelegramBot


async def main():
    settings = get_settings()
    stopped = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, stopped.set)
    if not settings.telegram.enabled or not settings.telegram.bot_token:
        logging.warning("Telegram waiting: set TELEGRAM__BOT_TOKEN and TELEGRAM__ENABLED=true, then recreate telegram")
        await stopped.wait()
        return
    bot = TelegramBot(settings.telegram.bot_token)
    await bot.start()
    try:
        await stopped.wait()
    finally:
        await bot.stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # Telegram HTTP URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
