# DownloaderBot

A Pyrogram Telegram bot that attempts downloads from URLs supported by
`yt-dlp`, then sends the downloaded file to the user's private chat.

## Files
- `bot.py`: starts the Telegram bot and Render health-check web server.
- `info.py`: environment-based configuration.
- `database.py`: MongoDB connection and user/download history helpers.
- `plugins/start.py`: `/start` and `/help`.
- `plugins/downloader.py`: URL detection, download attempt, and Telegram delivery.

## Required environment variables
- `API_ID`
- `API_HASH`
- `BOT_TOKEN`
- `DATABASE_URI`
- `DATABASE_NAME` (optional)
- `PORT` (optional; Render supplies this)
- `MAX_FILE_SIZE_MB` (optional)

Never commit your bot token, API hash, or MongoDB URI to GitHub.
If credentials have been shared publicly, rotate them.

## Run
```bash
pip install -r requirements.txt
python bot.py
```

## Important limitations
This is an automatic URL-detection and yt-dlp-based downloader, not a guarantee
that every hosting provider can be downloaded. MEGA, FileNext, TeraFile,
Google Drive, MediaFire, and Dropbox support varies by provider, URL type,
region, permissions, and current extractor support. Some require a separate
official API/connector or a publicly accessible direct-download URL.
It does not bypass logins, paywalls, DRM, or access restrictions.

Telegram upload size limits depend on the Bot API/client/server setup. Set
`MAX_FILE_SIZE_MB` conservatively for your deployment. The configured download
limit does not guarantee Telegram can upload a file of that size.
