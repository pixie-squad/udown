import json
import logging
import os
import tempfile
from time import perf_counter
from urllib.parse import urlparse
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import ORJSONResponse, Response
from odesli.Odesli import Odesli
from pydantic import BaseModel

from . import audio, utils, youtube

logger = logging.getLogger("udownloader")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)

ODESLI_KEY = os.getenv("UDOWNLOADER_ODESLI_API_KEY", "").strip() or None
ODESLI_CLIENT = Odesli(key=ODESLI_KEY) if ODESLI_KEY else Odesli()

app = FastAPI(docs_url=None, redoc_url=None)


class DownloadRequest(BaseModel):
    url: str
    download_flac: bool = False
    skip_song_link: bool = False
    artist: str | None = None
    title: str | None = None


def _resolve_song_url(url: str, skip_song_link: bool, hint_artist: str | None, hint_title: str | None) -> tuple[str, str]:
    """
    Resolves a song.link (or other) URL to a playback/downloadable YouTube URL.
    Returns (youtube_url, source_platform).
    """
    if youtube.get_video_id(url):
        return url, "youtube"

    parsed = urlparse(url)
    
    if "song.link" in parsed.netloc or "odesli.co" in parsed.netloc:
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2 and path_parts[0] == "y":
            vid_id = path_parts[1]
            return f"https://www.youtube.com/watch?v={vid_id}", "youtube"

    if skip_song_link:
        raise HTTPException(400, "Could not resolve URL (skip_song_link=True)")

    try:
        data = ODESLI_CLIENT.getByUrl(url)
        if hasattr(data, '__dict__'):
            data = utils.to_plain(data)
    except Exception as e:
        logger.warning(f"Odesli API error: {e}")
        data = None

    if not data:
        if hint_artist and hint_title:
            return f"ytsearch1:{hint_artist} - {hint_title}", "ytsearch_hint"
        raise HTTPException(404, "Could not resolve song info from Odesli")

    songs_by_provider = data.get("songsByProvider", {})
    for platform in ("youtubeMusic", "youtube"):
        if platform in songs_by_provider:
            entity = songs_by_provider[platform]
            plinks = entity.get("linksByPlatform", {})
            if platform in plinks:
                return plinks[platform], platform

    links = data.get("linksByPlatform", {})
    for platform in ("youtubeMusic", "youtube"):
        if platform in links:
            val = links[platform]
            direct_url = val.get("url") if isinstance(val, dict) else val
            if direct_url:
                return direct_url, platform

    # Fallback to other supported platforms if YouTube is unavailable
    FALLBACK_PLATFORMS = ("soundcloud", "audius", "audiomack")
    
    for platform in FALLBACK_PLATFORMS:
        if platform in songs_by_provider:
            entity = songs_by_provider[platform]
            plinks = entity.get("linksByPlatform", {})
            if platform in plinks:
                return plinks[platform], platform

    for platform in FALLBACK_PLATFORMS:
        if platform in links:
            val = links[platform]
            direct_url = val.get("url") if isinstance(val, dict) else val
            if direct_url:
                return direct_url, platform

    artist, title = None, None
    
    entities = []
    if "entitiesByUniqueId" in data:
        entities = data["entitiesByUniqueId"].values()
    elif "songsByProvider" in data:
        entities = data["songsByProvider"].values()
    

    if "song" in data:
        entities = list(entities) + [data["song"]]

    preferred_providers = {"spotify", "appleMusic", "itunes", "soundcloud", "audius", "audiomack"}
    
    for entity in entities:
        if entity.get("provider") in preferred_providers:
            artist = entity.get("artistName")
            title = entity.get("title")
            if artist and title:
                break
    if not (artist and title):
        for entity in entities:
            artist = entity.get("artistName")
            title = entity.get("title")
            if artist and title:
                break


    artist = hint_artist or artist
    title = hint_title or title

    if artist and title:
        import re
        safe_query = re.sub(r'[^\w\s\-\.\,\(\)\[\]]', '', f"{artist} - {title}")
        safe_query = re.sub(r'\s+', ' ', safe_query).strip()
        
        logger.info(f"Using sanitized search query: '{safe_query}' (original: '{artist} - {title}')")
        return f"ytsearch1:{safe_query}", "ytsearch_odesli"

    raise HTTPException(404, "No YouTube link found and insufficient metadata for search")



@app.get("/health")
@app.get("/healthz")
async def health():
    return ORJSONResponse({"status": "ok"})


@app.post("/v1/download/by_songlink")
async def download_by_songlink(payload: DownloadRequest):
    started = perf_counter()
    
    try:
        # Resolve
        resolve_start = perf_counter()
        target_url, platform = _resolve_song_url(
            payload.url, 
            payload.skip_song_link, 
            payload.artist, 
            payload.title
        )
        resolve_ms = int((perf_counter() - resolve_start) * 1000)

        # Download
        with tempfile.TemporaryDirectory(prefix="udownloader-") as tmp_dir_str:
            tmp_dir = os.path.abspath(tmp_dir_str)
            download_start = perf_counter()
            
            try:
                file_path = youtube.download_audio(
                    target_url, 
                    payload.download_flac, 
                    Path(tmp_dir)
                )
            except RuntimeError as e:
                raise HTTPException(502, str(e))
                
            download_ms = int((perf_counter() - download_start) * 1000)

            probe_start = perf_counter()
            info, duration = audio.read_audio_info(file_path, payload.download_flac)
            probe_ms = int((perf_counter() - probe_start) * 1000)

            content = file_path.read_bytes()
            ext = file_path.suffix.lstrip(".").lower()
            
            total_ms = int((perf_counter() - started) * 1000)

            headers = {
                "x-serve-time": f"{total_ms}ms",
                "x-stage-resolve-ms": str(resolve_ms),
                "x-stage-download-ms": str(download_ms),
                "x-stage-probe-ms": str(probe_ms),
                "x-thumbnail-url": youtube.get_thumbnail_url(target_url),
                "x-file-extension": ext,
                "x-duration-seconds": str(duration),
                "x-file-quality": json.dumps(info),
                "x-downloaded-from": platform.upper(),
            }
            
            return Response(
                content=content,
                media_type=audio.mime_from_extension(ext),
                headers=headers
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Download failed")
        raise HTTPException(500, f"Internal server error: {e}")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "1337"))
    uvicorn.run(app, host="0.0.0.0", port=port)

