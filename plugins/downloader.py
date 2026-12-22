import asyncio
import html
from html.parser import HTMLParser
import logging
import os
import re
import tempfile
import time
from urllib.parse import urlparse, urljoin
from urllib.request import Request, urlopen

import yt_dlp
from pyrogram import Client, filters
from pyrogram.types import Message

from database import save_download, save_user
from info import MAX_FILE_SIZE_MB

LOGGER = logging.getLogger(__name__)
MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024
URL_RE = re.compile(r"https?://[^\s<>()]+")


def extract_url(text):
    match = URL_RE.search(text or "")
    return match.group(0).rstrip(".,!?;") if match else None


def site_name(url):
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.") or "unknown"


class PublicVideoParser(HTMLParser):
    """Find publicly exposed HTML5 video URLs; does not bypass logins/DRM."""
    def __init__(self):
        super().__init__()
        self.media_urls = []
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "title":
            self.in_title = True
        if tag.lower() in ("video", "source"):
            src = attrs.get("src") or attrs.get("data-src")
            if src:
                self.media_urls.append(src)
        if tag.lower() == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key in ("og:video", "og:video:url", "twitter:player:stream"):
                value = attrs.get("content")
                if value:
                    self.media_urls.append(value)

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)


def download_public_html5_video(url, folder, progress_state):
    """Download a direct media URL exposed in a public page's HTML only."""
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; TelegramDownloader/1.0)"})
    with urlopen(request, timeout=30) as response:
        content_type = (response.headers.get("Content-Type") or "").lower()
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            raise RuntimeError("The page is not publicly readable HTML.")
        page_url = response.geturl()
        page = response.read(5 * 1024 * 1024).decode("utf-8", errors="ignore")

    parser = PublicVideoParser()
    parser.feed(page)
    candidates = []
    for raw in parser.media_urls:
        media_url = urljoin(page_url, html.unescape(raw.strip()))
        if urlparse(media_url).scheme in ("http", "https"):
            candidates.append(media_url)

    # Only use media URLs explicitly exposed by the page. No token guessing,
    # login automation, DRM handling, or access-control bypass.
    media_url = next((u for u in candidates if urlparse(u).path.lower().endswith(
        (".mp4", ".webm", ".mov", ".m4v", ".mkv")
    )), None)
    if not media_url:
        raise RuntimeError("No public HTML5 video source was found on the page.")

    req = Request(media_url, headers={"User-Agent": "Mozilla/5.0 (compatible; TelegramDownloader/1.0)"})
    with urlopen(req, timeout=45) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_FILE_SIZE:
            raise RuntimeError(f"File is larger than configured limit ({MAX_FILE_SIZE_MB} MB).")
        ext = os.path.splitext(urlparse(response.geturl()).path)[1].lower() or ".mp4"
        filepath = os.path.join(folder, "public_video" + ext)
        downloaded = 0
        with open(filepath, "wb") as output:
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                downloaded += len(chunk)
                if downloaded > MAX_FILE_SIZE:
                    raise RuntimeError(f"File is larger than configured limit ({MAX_FILE_SIZE_MB} MB).")
                output.write(chunk)
                if length:
                    progress_state["percent"] = min(100, int(downloaded * 100 / int(length)))
    progress_state["percent"] = 100
    title = " ".join(parser.title_parts).strip() or "Downloaded video"
    return filepath, title


def download_with_ytdlp(url, folder, progress_state):
    def hook(data):
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            if total:
                progress_state["percent"] = min(
                    100, int(data.get("downloaded_bytes", 0) * 100 / total)
                )
        elif data.get("status") == "finished":
            progress_state["percent"] = 100

    options = {
        "outtmpl": os.path.join(folder, "%(title).120B.%(ext)s"),
        "format": "best[ext=mp4]/best",
        "noplaylist": True,
        "max_filesize": MAX_FILE_SIZE,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
        "socket_timeout": 30,
        "progress_hooks": [hook],
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)
        filepath = ydl.prepare_filename(info)

    if not os.path.isfile(filepath):
        candidates = [
            os.path.join(folder, name)
            for name in os.listdir(folder)
            if os.path.isfile(os.path.join(folder, name))
        ]
        if not candidates:
            raise RuntimeError("Downloaded file was not found.")
        filepath = max(candidates, key=os.path.getsize)

    size = os.path.getsize(filepath)
    if size > MAX_FILE_SIZE:
        raise RuntimeError(
            f"File is larger than configured limit ({MAX_FILE_SIZE_MB} MB)."
        )

    return filepath, info.get("title") or os.path.basename(filepath)


@Client.on_message(filters.private & filters.text & ~filters.command(["start", "help"]))
async def auto_downloader(client: Client, message: Message):
    url = extract_url(message.text)
    if not url:
        return

    user = message.from_user
    if user:
        await save_user(user)

    site = site_name(url)
    status = await message.reply_text(
        f"🔎 Link received\n🌐 Site: {site}\n⏳ Checking download support..."
    )

    progress_state = {"percent": 0}
    last_edit = {"time": 0}

    try:
        with tempfile.TemporaryDirectory(prefix="tgdl_") as folder:
            await status.edit_text("⬇️ Downloading...")

            def download_with_fallback():
                try:
                    return download_with_ytdlp(url, folder, progress_state)
                except Exception as ytdlp_error:
                    LOGGER.info("yt-dlp could not handle %s: %s; trying public HTML5 fallback", url, ytdlp_error)
                    try:
                        return download_public_html5_video(url, folder, progress_state)
                    except Exception as fallback_error:
                        raise RuntimeError(
                            f"yt-dlp: {str(ytdlp_error)[:250]} | public HTML5 fallback: {str(fallback_error)[:250]}"
                        ) from fallback_error

            task = asyncio.create_task(
                asyncio.to_thread(download_with_fallback)
            )

            while not task.done():
                now = time.monotonic()
                if now - last_edit["time"] >= 5:
                    percent = progress_state["percent"]
                    try:
                        await status.edit_text(
                            f"⬇️ Downloading...\nProgress: {percent}%"
                        )
                    except Exception:
                        pass
                    last_edit["time"] = now
                await asyncio.sleep(1)

            filepath, title = await task
            await status.edit_text("⬆️ Uploading to Telegram...")

            size = os.path.getsize(filepath)
            caption = f"✅ {title}\n🌐 Source: {site}"

            if filepath.lower().endswith((".mp4", ".mkv", ".mov", ".webm")):
                await message.reply_video(
                    video=filepath,
                    caption=caption[:1024],
                    supports_streaming=True,
                )
            else:
                await message.reply_document(
                    document=filepath,
                    caption=caption[:1024],
                )

            if user:
                await save_download(
                    user.id, url, site, title, "completed"
                )
            await status.delete()

    except Exception as exc:
        LOGGER.exception("Download failed for %s", url)
        if user:
            try:
                await save_download(
                    user.id, url, site, None, "failed"
                )
            except Exception:
                LOGGER.exception("Could not save failed download")
        try:
            await status.edit_text(
                "❌ Could not download this link.\n"
                f"Reason: {str(exc)[:700]}\n\n"
                "The host may need a dedicated connector, login, or "
                "may block automated downloads."
            )
        except Exception:
            pass
