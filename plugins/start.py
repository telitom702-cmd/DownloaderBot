from pyrogram import Client, filters
from pyrogram.types import Message


@Client.on_message(filters.private & filters.command(["start", "help"]))
async def start_handler(client: Client, message: Message):
    await message.reply_text(
        "👋 Welcome to Downloader Bot!\n\n"
        "Send a publicly accessible video or file URL.\n"
        "The bot will try a supported downloader and send the result here.\n\n"
        "Note: Some hosting sites require a dedicated official connector "
        "and may not be supported."
    )
