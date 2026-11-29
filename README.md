# Speech to Text

A web service where you speak in English, Hindi, or a mix of both and see the words appear in real time. Each transcription can be saved to a relational database and managed from a dashboard with full CRUD (create, view, edit, delete, search).

## Features

- **Real-time transcription** in the browser using the Web Speech API. Interim words show in grey while you speak and become final once recognised.
- **Languages:** English (India), which also copes well with Hinglish, Hindi (`hi-IN`), and English (US). Chrome and Edge are recommended.
- **Save** a transcription to the database, with the language and recording duration.
- **Dashboard** listing transcriptions, newest first, with paging and case-insensitive search.
- **CRUD:** create, read (single and list), update (edit text or language in a dialog), and delete (with confirmation).
- **Read aloud** using the browser's speech synthesis, which costs nothing and needs no key.

## Architecture

```
Browser (static/)                 FastAPI (app/)                  Relational DB
┌──────────────────────┐   REST   ┌────────────────────────┐  SQL  ┌──────────────┐
│ Web Speech API       │ ───────► │ /api/transcriptions    │ ────► │ SQLite (dev) │
│ (live STT in browser)│ ◄─────── │ CRUD + search + paging │ ◄──── │ MySQL / PG   │
│ Dashboard (CRUD UI)  │          │ SQLAlchemy 2.0 models  │       └──────────────┘
└──────────────────────┘          └────────────────────────┘
```

- `app/main.py`: routes and the static frontend.
- `app/models.py`: the `transcriptions` table.
- `app/schemas.py`: request and response validation (Pydantic v2).
- `app/db.py`: engine configured from `DATABASE_URL`.
- `static/`: HTML, CSS and vanilla JavaScript. No build step.
- `tests/test_api.py`: API tests covering CRUD, validation, paging, and search.

### About the speech engine

Live transcription runs in the browser through the Web Speech API. This keeps the service free to run and avoids sending audio to a paid third-party API. The trade-off is that the recogniser is provided by the browser, so accuracy and the languages available depend on the browser and OS. Chrome handles one language per session, so for mixed Hindi and English speech the app uses `en-IN`, which recognises common Hindi words written in Latin script reasonably well. Switching to `hi-IN` favours Devanagari output.

The `source` column records where a transcription came from. This leaves room to add a server-side engine later, such as a self-hosted `faster-whisper` service or the Gemini Live API, without changing the schema or the dashboard.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/transcriptions?q=&limit=&offset=` | List and search, returns `{items, total, limit, offset}` |
| POST | `/api/transcriptions` | Create (`201`) |
| GET | `/api/transcriptions/{id}` | Read one |
| PUT | `/api/transcriptions/{id}` | Partial update (any of `text`, `language`, `duration_seconds`) |
| DELETE | `/api/transcriptions/{id}` | Delete (`204`) |

Interactive docs are at `/docs`.

Example:

```bash
curl -X POST http://localhost:8000/api/transcriptions \
  -H 'content-type: application/json' \
  -d '{"text":"Mera naam Gaurav hai","language":"hi-IN+en-IN","duration_seconds":3.5}'
```

## Run locally

Requirements: Python 3.11+ and a modern Chromium-based browser.

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

uvicorn app.main:app --reload          # uses SQLite by default
```

Open http://localhost:8000, allow microphone access, and start speaking. The browser only allows microphone capture on `localhost` or HTTPS.

Run the tests:

```bash
pytest
```

## Database configuration

Set `DATABASE_URL`. The tables are created automatically at startup.

| Database | Example URL |
|---|---|
| SQLite (default) | `sqlite:///./transcriptions.db` |
| PostgreSQL | `postgresql+psycopg2://user:pass@host:5432/speech` |
| MySQL | `mysql+pymysql://user:pass@host:3306/speech` |

`postgres://` URLs, which many hosts provide, are accepted too.

## Deploy

The included `Dockerfile` works on any container host (Render, Railway, Fly.io, Google Cloud Run, and similar). The app reads `PORT` from the environment.

**Render or Railway (simplest):**
1. Push this repository to GitHub.
2. Create a new Web Service from the repo. Use the Docker runtime, or set build command `pip install -r requirements.txt` and start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Add a managed PostgreSQL database and set `DATABASE_URL` to its connection string.
4. Deploy. The app is served over HTTPS, so microphone access works.

Without `DATABASE_URL`, the app falls back to SQLite. That is fine for a demo, but the file is lost whenever the container restarts.

## Known limitations

- Web Speech recognition runs in the browser, so it needs Chrome or Edge and an internet connection in some browsers.
- Chrome handles one recognition language at a time. Truly code-switched speech is transcribed best with `en-IN`, and mixed Devanagari and Latin output is not guaranteed.
- There is no authentication. Anyone who can reach the URL can read and change all transcriptions. Add auth before exposing it publicly with real data.
- Schema changes need a migration tool such as Alembic. The app only runs `create_all`.

## Next steps

- Add a server-side engine (self-hosted `faster-whisper` over WebSocket, or the Gemini Live API) and store the result with `source="whisper"` or `source="gemini"`.
- Add Alembic migrations and user accounts.
- Add export to CSV or TXT from the dashboard.
