FROM python:3.12-slim

WORKDIR /app

RUN set -ex \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        aria2 \
        ffmpeg \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY . /app/udownloader

EXPOSE 1337

ENTRYPOINT ["uvicorn", "udownloader.app:app", "--host", "0.0.0.0", "--port", "1337"]
