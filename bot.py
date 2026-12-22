import asyncio
import logging
import os

from aiohttp import web
from pyrogram import Client, idle

from info import API_ID, API_HASH, BOT_TOKEN, SESSION

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
LOGGER = logging.getLogger(__name__)


async def create_web_app():
    web_app = web.Application()

    async def health_check(request):
        return web.Response(text="Downloader Bot is running!")

    web_app.router.add_get("/", health_check)
    web_app.router.add_get("/health", health_check)
    return web_app


async def start_web_server():
    web_app = await create_web_app()
    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
    )
    await site.start()
    LOGGER.info("Web server started")
    return runner


async def start_bot():
    if API_ID <= 0 or not API_HASH or not BOT_TOKEN:
        raise RuntimeError("Set API_ID, API_HASH and BOT_TOKEN environment variables.")

    app = Client(
        SESSION,
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=BOT_TOKEN,
        plugins={"root": "plugins"},
        workdir=".",
    )

    runner = None
    started = False
    try:
        await app.start()
        started = True
        me = await app.get_me()
        LOGGER.info("Started as @%s", me.username)
        runner = await start_web_server()
        await idle()
    finally:
        if runner:
            await runner.cleanup()
        if started:
            await app.stop()


if __name__ == "__main__":
    asyncio.run(start_bot())
