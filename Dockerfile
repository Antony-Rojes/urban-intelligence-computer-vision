FROM python:3.11-slim

WORKDIR /app

# ffmpeg/libgl are commonly needed by opencv for video decode even in headless mode
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Scratch dirs only -- ephemeral on Render, recreated by core/config.py
# anyway, but having them pre-created avoids a first-request race.
RUN mkdir -p uploads/videos uploads/live_refs uploads/live_frames frames

ENV HOST=0.0.0.0

# Render (and most PaaS platforms) inject PORT at runtime and route
# traffic to whatever value that is -- never hardcode a port here.
# Shell form so $PORT actually expands; falls back to 8000 for local
# `docker run` where PORT isn't set.
CMD uvicorn core.main:app --host 0.0.0.0 --port ${PORT:-8000}
