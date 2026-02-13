import json
import mimetypes
import subprocess
from pathlib import Path

class AudioError(Exception):
    pass

def mime_from_extension(ext: str) -> str:
    if ext == "flac":
        return "audio/flac"
    if ext == "mp3":
        return "audio/mpeg"
    guessed, _ = mimetypes.guess_type(f"file.{ext}")
    return guessed or "application/octet-stream"

def read_audio_info(file_path: Path, highest_available: bool) -> tuple[dict, int]:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=bit_rate,sample_rate,bits_per_raw_sample,bits_per_sample:format=duration,bit_rate",
        "-of", "json",
        str(file_path),
    ]
    
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(proc.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        # Fallback if probe fails
        return {
            "bit_depth": None,
            "bitrate_kbps": 0,
            "sample_rate_khz": 0,
            "highest_available": highest_available,
        }, 0

    streams = data.get("streams", [])
    stream = streams[0] if streams else {}
    fmt = data.get("format", {})

    # Extract details
    try:
        bit_rate = int(stream.get("bit_rate") or fmt.get("bit_rate") or 0)
        sample_rate = int(stream.get("sample_rate") or 0)
        duration = float(fmt.get("duration") or 0)
        
        # Determine bit depth
        bd = stream.get("bits_per_raw_sample") or stream.get("bits_per_sample")
        bit_depth = int(bd) if bd else None
        
        # Estimate bitrate if missing
        if bit_rate <= 0 and duration > 0:
            bit_rate = int((file_path.stat().st_size * 8) / duration)
            
        quality = {
            "bit_depth": bit_depth,
            "bitrate_kbps": int(round(bit_rate / 1000)),
            "sample_rate_khz": int(round(sample_rate / 1000)),
            "highest_available": highest_available,
        }
        return quality, int(duration)
        
    except (ValueError, TypeError):
        return {
            "bit_depth": None,
            "bitrate_kbps": 0,
            "sample_rate_khz": 0,
            "highest_available": highest_available,
        }, 0
