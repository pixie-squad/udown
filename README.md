# uDownloader

A lightweight, bloat-free API service that resolves song links (Spotify, Apple Music, etc.) via Odesli/Songlink and downloads the audio using `yt-dlp`.

## Prerequisites

- **Python 3.10+**
- **FFmpeg** (must be installed and available in your system `PATH` for audio conversion and probing).

## Setup

1.  **Install dependencies:**
    ```bash
    pip install -r udownloader/requirements.txt
    ```

2.  **Environment Variables (Optional):**
    You can set these in your shell or a `.env` file (if you use a loader):

    - `PORT`: Server port (default: `1337`)
    - `UDOWNLOADER_ODESLI_API_KEY`: Key for Odesli API (optional, avoids rate limits).
    - `UDOWNLOADER_CONCURRENT_FRAGMENTS`: `yt-dlp` download concurrency (default: `8`).
    - `UDOWNLOADER_FFMPEG_THREADS`: Threads for transcoding (default: `0` / auto).

## Running the Server

Run the `udownloader` package as a module from the project root:

```bash
# Windows
$env:PYTHONPATH="."
python -m udownloader.app

# Linux/Mac
export PYTHONPATH=$PWD
python -m udownloader.app
```

The server will start on `http://0.0.0.0:1337`.

## API Usage

### `POST /v1/download/by_songlink`

Downloads the audio for a given URL.

**Request Body (JSON):**

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `url` | `str` | **Required** | The source URL (Spotify, Apple Music, YouTube, Song.link, etc.) |
| `download_flac` | `bool` | `false` | If `true`, attempts to download/convert to FLAC. Otherwise MP3. |
| `skip_song_link` | `bool` | `false` | If `true`, skips the Odesli resolution (only works for direct YouTube links). |
| `artist` | `str` | `null` | Optional hint to help search if Odesli fails. |
| `title` | `str` | `null` | Optional hint to help search if Odesli fails. |

**Response:**
- Returns the audio file stream.
- Includes custom headers:
    - `x-file-extension`: `mp3` or `flac`
    - `x-duration-seconds`: Audio duration
    - `x-file-quality`: JSON string with bitrate/sample rate info
    - `x-thumbnail-url`: URL to the YouTube thumbnail
