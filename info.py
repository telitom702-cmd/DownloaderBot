from os import environ

SESSION = environ.get("SESSION", "DownloaderBot")
API_ID = int(environ.get("API_ID", "24776633"))
API_HASH = environ.get("API_HASH", "57b1f632044b4e718f5dce004a988d69")
BOT_TOKEN = environ.get("BOT_TOKEN", "")

ADMINS = [
    int(x) for x in environ.get("ADMINS", "").replace(",", " ").split()
    if x.isdigit()
]

DATABASE_URI = environ.get("DATABASE_URI", "")
DATABASE_NAME = environ.get("DATABASE_NAME", "DownloaderBotDB")
PORT = int(environ.get("PORT", "8080"))

# Configure this according to the Telegram API/server you use.
MAX_FILE_SIZE_MB = int(environ.get("MAX_FILE_SIZE_MB", "1900"))
