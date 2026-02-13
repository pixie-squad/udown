import logging
import os
import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from yt_dlp import YoutubeDL

from .utils import env_flag, env_int

logger = logging.getLogger("udownloader.youtube")

YOUTUBE_DOMAINS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

def get_video_id(url: str) -> str | None:
    """Extracts YouTube video ID from a URL."""
    try:
        parsed = urlparse(url)
    except Exception:
        return None

    host = parsed.netloc.lower().split(":")[0].replace("www.", "").replace("m.", "").replace("music.", "")
    if host not in {"youtube.com", "youtu.be"}:
        return None

    if host == "youtu.be":
        return parsed.path.strip("/").split("/")[0]

    path = parsed.path
    if path == "/watch":
        return parse_qs(parsed.query).get("v", [None])[0]
    
    for prefix in ("/shorts/", "/embed/", "/live/"):
        if path.startswith(prefix):
            return path.split(prefix)[1].split("/")[0]
            
    return None

def get_thumbnail_url(url: str) -> str:
    vid_id = get_video_id(url)
    return f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg" if vid_id else ""

def download_audio(url: str, download_flac: bool, target_dir: Path) -> Path:
    """Downloads audio from a YouTube URL to the target directory."""
    
    # Configuration
    concurrent_fragments = env_int("UDOWNLOADER_CONCURRENT_FRAGMENTS", 8, 1, 32)
    ffmpeg_threads = env_int("UDOWNLOADER_FFMPEG_THREADS", 0, 0, 64)
    use_aria2 = env_flag("UDOWNLOADER_USE_ARIA2", False)
    force_ipv4 = env_flag("UDOWNLOADER_FORCE_IPV4", True)
    cookies_file = os.getenv("UDOWNLOADER_YOUTUBE_COOKIES_FILE", "").strip()
    
    audio_format = "flac" if download_flac else "mp3"
    
    # If using ytsearch, we must allow playlist entries (search results are a playlist)
    is_search = url.startswith("ytsearch")
    
    ydl_opts = {
        "format": "bestaudio/best",
        "noplaylist": not is_search,
        # "quiet": True,
        # "no_warnings": True,
        "verbose": True,
        "force_ipv4": force_ipv4,
        "concurrent_fragment_downloads": concurrent_fragments,
        "outtmpl": "audio.%(ext)s",
        "paths": {"home": str(target_dir)},
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": audio_format,
            "preferredquality": "0",
        }],
    }

    # Add cookies if present
    if cookies_file and os.path.isfile(cookies_file):
        ydl_opts["cookiefile"] = cookies_file

    # Aria2 support
    if use_aria2:
        ydl_opts["external_downloader"] = "aria2c"
        ydl_opts["external_downloader_args"] = {
            "aria2c": ["-x16", "-s16", "-j1", "-k1M", "--console-log-level=warn"]
        }
        
    # Extra ffmpeg args for FLAC
    if download_flac:
        ydl_opts["postprocessor_args"] = {
            "ExtractAudio": ["-compression_level", "0", "-threads", str(ffmpeg_threads)]
        }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        raise RuntimeError(f"yt-dlp download failed: {e}") from e

    expected_file = target_dir / f"audio.{audio_format}"
    if expected_file.is_file():
        return expected_file
    files = list(target_dir.glob("*"))
    
    if not files:
        logger.error(f"Directory {target_dir} is empty after download!")
        raise RuntimeError(f"Download finished but file not found in {target_dir}")
        
    found_file = sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)[0]
    logger.warning(f"Expected {expected_file.name} but found {found_file.name}")
    return found_file
