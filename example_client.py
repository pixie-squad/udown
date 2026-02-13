import json
import urllib.request
import urllib.error
import sys
import time

SERVER_URL = "http://127.0.0.1:1337/v1/download/by_songlink"

def download_song(song_url: str, output_filename: str = "downloaded_song.mp3", flac: bool = False):
    payload = {
        "url": song_url,
        "download_flac": flac
    }
    
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        SERVER_URL, 
        data=data, 
        headers={
            "Content-Type": "application/json",
            "User-Agent": "uDownloader-Example/1.0"
        },
        method="POST"
    )

    print(f"[-] Requesting: {song_url}")
    print(f"[-] Format: {'FLAC' if flac else 'MP3'}")
    
    start_time = time.time()
    
    try:
        with urllib.request.urlopen(req) as response:
            # Check headers
            headers = response.info()
            ext = headers.get("x-file-extension", "mp3")
            duration = headers.get("x-duration-seconds", "?")
            
            final_filename = output_filename
            if not final_filename.endswith(f".{ext}"):
                final_filename = f"{output_filename.rsplit('.', 1)[0]}.{ext}"

            print(f"[-] Server processing time: {headers.get('x-serve-time', '?')}")
            print(f"[-] Duration: {duration}s")
            
            # Download stream
            print(f"[-] Downloading to {final_filename}...")
            with open(final_filename, "wb") as f:
                while True:
                    chunk = response.read(8192)
                    if not chunk:
                        break
                    f.write(chunk)
            
            elapsed = time.time() - start_time
            print(f"[+] Done! Total time: {elapsed:.2f}s")
            print(f"[+] Saved to: {final_filename}")

    except urllib.error.URLError as e:
        print(f"[!] Error: {e}")
        if hasattr(e, 'read'):
            print(f"[!] Details: {e.read().decode('utf-8')}")
        print("\nMake sure the server is running on port 1337!")
        sys.exit(1)

if __name__ == "__main__":
    # Example usage:
    # python example_client.py "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"
    
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        print("No URL provided, using default example...")
        target = "https://www.youtube.com/watch?v=BaW_jenozKc" # Rick Astley

    download_song(target, flac=False)
