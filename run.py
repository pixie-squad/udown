import os
import uvicorn
from udownloader.app import app

if __name__ == "__main__":
    port = int(os.getenv("PORT", "1337"))
    uvicorn.run(app, host="0.0.0.0", port=port)
