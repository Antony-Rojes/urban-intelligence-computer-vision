# Urban Intelligence — Fleet Command

AI-powered mobile urban intelligence platform that treats public-transport
buses as a distributed network of camera sensors. Upload bus-camera footage,
dispatch one of 20 intelligence tasks (road condition, traffic, vehicle
search, alerts), and get an evidence-backed result: confidence, description,
and the actual frames the model looked at.

Built for SIH Problem Statement 26124 (Bharat Electronics Limited).

## What changed from the original prototype

The original hackathon MVP worked but had a few issues that would bite you
during a live demo or a longer build: a Gemini model name that doesn't exist,
synchronous requests that block the whole server during analysis, evidence
frames that get wiped every time a new video is analyzed, no persisted
history, and no retry logic for transient API errors. This version fixes all
of that:

- **Correct, future-proof model name.** Uses `gemini-flash-latest`, a
  Google-maintained alias that always points at the current recommended
  Flash model, instead of a hardcoded dated string that 404s when Google
  retires it.
- **Async job pipeline.** `/api/analyze` returns immediately with a job ID;
  the actual video processing + Gemini call runs as a background task, so
  one slow analysis doesn't block anyone else's upload.
- **Persisted history.** Every job (queued → processing → completed/failed)
  is written to SQLite, so past results, evidence, and reports survive a
  server restart and show up in the "Event log."
- **Per-job evidence.** Frames extract into `frames/<job_id>/` instead of a
  single shared folder, so concurrent jobs don't clobber each other's
  evidence and old results stay viewable.
- **Real retry logic.** Each Gemini API key gets a few attempts with
  exponential backoff (via `tenacity`) before the manager rotates to the
  next key, instead of giving up on the first transient error.
- **Redesigned dashboard.** A three-pane "control room" layout (task rail,
  main stage, live event log) instead of a single scrolling form.
- **Tests, Docker, structured logging, and a `.gitignore` that actually
  keeps secrets out of git.**

## Quick start (local)

```bash
python3 -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt

cp .env.example .env
# edit .env and add at least one GEMINI_API_KEY_*

uvicorn core.main:app --reload
```

Open http://127.0.0.1:8000.

## Quick start (Docker)

```bash
cp .env.example .env   # add your API key(s)
docker compose up --build
```

## Running tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

The API tests don't call Gemini — they check routing, validation, and the
database layer, so they run without any API key configured.

## Project layout

```
core/
  config.py          # all settings/paths in one place
  database.py         # SQLite persistence for jobs/history
  job_manager.py       # orchestrates the async analysis pipeline
  video_processor.py    # validates + inspects uploaded video
  frame_extractor.py    # extracts N frames per job into frames/<job_id>/
  prompt_manager.py     # feature -> prompt file mapping + category catalog
  gemini_manager.py     # Gemini calls with retry + API key rotation
  json_parser.py        # parses/validates the model's JSON response
  report_generator.py   # writes reports/generated/<job_id>.json
  main.py               # FastAPI app + routes
index.html, css/, js/    # vanilla HTML/CSS/JS dashboard (no build step)
prompts/                 # one prompt file per feature, by category
road_intelligence/, traffic_intelligence/, intelligent_search/,
command_events/          # features.json per category (drives the nav + prompt map)
tests/                    # pytest suite
```

## API

| Method | Path                       | Purpose                                    |
|--------|----------------------------|---------------------------------------------|
| GET    | `/api/health`              | Service + model + configured-key status      |
| GET    | `/api/features`            | Feature categories for the nav               |
| POST   | `/api/upload`               | Upload a video, get back a stored filename   |
| POST   | `/api/analyze`              | Queue an analysis job, returns a job id      |
| GET    | `/api/jobs/{job_id}`         | Poll a job's status/result                   |
| GET    | `/api/jobs?limit=&feature=`  | Recent job history (the event log)           |
| GET    | `/api/frames/{job_id}/{file}` | Serve one evidence frame                    |

## Configuration

All settings live in `.env` (see `.env.example` for the full list with
comments). The important ones:

- `GEMINI_API_KEY_1..4` — at least one is required. The app rotates across
  whichever are set.
- `GEMINI_MODEL_NAME` — defaults to `gemini-flash-latest`; override to pin
  a specific dated model.
- `DASHBOARD_API_KEY` — optional. Set this to require an `X-API-Key` header
  on every `/api/*` call, once you're past the open hackathon-demo stage.

## What's still a prototype

This is a software pipeline demonstrating the intelligence layer — it does
not include physical bus hardware integration, live GPS, a GIS map, or
production-grade computer-vision models. Those are the natural next steps
once the software architecture (this repo) is validated.

## Security note

Never commit `.env`. If a real API key ever ends up in a shared zip, a
screenshot, or a public repo, treat it as compromised and rotate it at
https://aistudio.google.com/apikey immediately — don't wait to see if it
gets abused first.
