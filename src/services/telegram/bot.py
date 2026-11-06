"""Telegram frontend using the same traced and cached API as Gradio."""

import os

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters


class TelegramBot:
    def __init__(self, bot_token: str, **kwargs):
        self.application = Application.builder().token(bot_token).build()
        self.api_url = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
        self.application.add_handler(CommandHandler("start", self._help))
        self.application.add_handler(CommandHandler("help", self._help))
        self.application.add_handler(CommandHandler("ask", self._ask))
        self.application.add_handler(CommandHandler("search", self._search))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._ask))

    async def start(self):
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()

    async def stop(self):
        await self.application.updater.stop()
        await self.application.stop()
        await self.application.shutdown()

    async def _help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Ask a research question, or use /ask <question> and /search <keywords>.")

    async def _ask(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = " ".join(context.args) if update.message.text.startswith("/ask") else update.message.text
        if not query:
            await update.message.reply_text("Usage: /ask <question>")
            return
        await update.message.chat.send_action("typing")
        try:
            async with httpx.AsyncClient(timeout=180) as client:
                result = await client.post(f"{self.api_url}/ask", json={"query": query})
                result.raise_for_status()
            data = result.json()
            answer = data["answer"]
            for citation in data.get("citations", []):
                answer += f"\n\n[{citation['label']}] {citation.get('title', '')}\n{citation.get('excerpt', '')[:600]}\n{citation['source']}\nClaim support not independently reviewed."
            if not data.get("citations"):
                answer += "\n\nSources:\n" + "\n".join(data.get("sources", []))
            for start in range(0, len(answer), 4000):
                await update.message.reply_text(answer[start : start + 4000], disable_web_page_preview=True)
        except httpx.HTTPError:
            await update.message.reply_text("The research API could not answer. Check its health and logs.")

    async def _search(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = " ".join(context.args)
        if not query:
            await update.message.reply_text("Usage: /search <keywords>")
            return
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                result = await client.post(f"{self.api_url}/hybrid-search/", json={"query": query, "size": 5})
                result.raise_for_status()
            data = result.json()
            hits = data.get("hits", [])
            lines = list(dict.fromkeys(f"{hit.get('title', '')}\nhttps://arxiv.org/abs/{hit['arxiv_id']}" for hit in hits))
            text = "\n\n".join(lines) or "No papers found."
            await update.message.reply_text(text[:4000], disable_web_page_preview=True)
        except httpx.HTTPError:
            await update.message.reply_text("Search failed. Check the API and embedding credentials.")
