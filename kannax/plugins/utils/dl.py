"""Downloader unificado (yt-dlp) para TikTok, Instagram, Reddit e X/Twitter."""

import asyncio
import glob
import os
from time import time
from urllib.parse import urlparse

import yt_dlp

from kannax import Config, Message, kannax

_SITES = {
    "tiktok": ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com", "musical.ly"),
    "instagram": ("instagram.com", "instagr.am"),
    "reddit": ("reddit.com", "redd.it"),
    "twitter": ("twitter.com", "x.com", "t.co"),
}


def site_of(url: str):
    """Devolve o nome do site para uma URL suportada, ou None."""
    host = (urlparse(url).hostname or "").lower()
    for site, domains in _SITES.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return site
    return None


def _download(url: str, folder: str):
    opts = {
        "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
        "format": "best[height<=1080][ext=mp4]/best[height<=1080]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
        "socket_timeout": 30,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


@kannax.on_cmd(
    "dl",
    about={
        "header": "Baixa vídeos de TikTok, Instagram, Reddit e X/Twitter",
        "description": "Sem API de terceiros: usa yt-dlp. Prefere o vídeo sem marca d'água quando disponível.",
        "usage": "{tr}dl [link]",
        "types": list(_SITES),
        "examples": [
            "{tr}dl https://vm.tiktok.com/...",
            "{tr}dl https://www.instagram.com/reel/...",
            "{tr}dl https://www.reddit.com/r/.../comments/...",
            "{tr}dl https://x.com/.../status/...",
        ],
    },
)
async def dl(message: Message):
    url = (message.input_or_reply_str or "").strip()
    site = site_of(url)
    if not site:
        await message.err(
            "Link não suportado. Use TikTok, Instagram, Reddit ou X/Twitter.",
            del_in=8,
        )
        return
    await message.edit(f"`Baixando vídeo do {site} ...`")
    folder = os.path.join(Config.DOWN_PATH, str(time()).replace(".", ""))
    os.makedirs(folder, exist_ok=True)
    try:
        await asyncio.to_thread(_download, url, folder)
        files = [
            f for f in glob.glob(os.path.join(folder, "*"))
            if not f.lower().endswith((".jpg", ".png", ".webp", ".part"))
        ]
        if not files:
            raise RuntimeError("nenhum arquivo baixado")
        path = max(files, key=os.path.getsize)
        reply_id = (
            message.reply_to_message.message_id if message.reply_to_message else None
        )
        if path.lower().endswith((".mp4", ".webm", ".mkv", ".mov")):
            await message.client.send_video(
                chat_id=message.chat.id,
                video=path,
                reply_to_message_id=reply_id,
            )
        elif path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            await message.client.send_photo(
                chat_id=message.chat.id,
                photo=path,
                reply_to_message_id=reply_id,
            )
        else:
            await message.client.send_document(
                chat_id=message.chat.id,
                document=path,
                reply_to_message_id=reply_id,
            )
        await message.delete()
    except Exception as err:
        await message.err(f"`Falha no download: {err}`", del_in=10)
    finally:
        for file in glob.glob(os.path.join(folder, "*")):
            try:
                os.remove(file)
            except OSError:
                pass
        try:
            os.rmdir(folder)
        except OSError:
            pass
