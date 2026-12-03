# CommitMind

CommitMind turns WhatsApp conversations into persistent, searchable commitment
memory. It uses OpenRouter for optional AI extraction, SQLite for storage, and
a React dashboard backed by FastAPI.

## Features

- Parse WhatsApp TXT exports with 12-hour/24-hour timestamps and multiline
  messages.
- Extract commitments using OpenRouter and retain the provider/model provenance.
- Track pending, completed, overdue, cancelled, and updated statuses.
- Pin commitments and delete them through explicit, confirmed actions.
- Record status and deadline changes in an append-only commitment history table.
- Search and filter memory, inspect evidence, and update statuses/deadlines.
- View completed work, weekly progress, and recent AI-extracted commitments.
- Evaluate a rule-based baseline on a labeled held-out synthetic dataset.
- Run optional OpenRouter evaluation separately from the baseline.

## Setup

Use Python 3.10+ and Node.js 20.19+.

```powershell
Set-Location 'C:\path\to\CommitMind'
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `OPENROUTER_API_KEY` in `.env` to enable AI extraction. The default model is
`openrouter/free`; `OPENROUTER_MODEL` can select another OpenRouter model. Never
commit `.env`.

Install the frontend dependencies:

```powershell
Set-Location 'C:\path\to\CommitMind\frontend'
npm.cmd install
```

## Run

In the first PowerShell terminal:

```powershell
Set-Location 'C:\path\to\CommitMind'
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a second terminal:

```powershell
Set-Location 'C:\path\to\CommitMind\frontend'
npm.cmd run dev
```

Open `http://127.0.0.1:5173`. FastAPI's interactive API documentation is at
`http://127.0.0.1:8000/docs`.

To keep chat text local, turn off **Use OpenRouter AI** in the dashboard. When
enabled, the submitted conversation text is sent to OpenRouter for processing.
Uploads are parsed in memory and are not written to disk.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Health check |
| POST | `/api/process` | Process pasted WhatsApp text |
| POST | `/api/upload` | Validate and process a `.txt` export |
| POST | `/api/extract` | Extract without saving |
| GET | `/api/commitments` | List/search/filter commitments |
| GET | `/api/commitments/search?q=...` | Search commitments |
| GET | `/api/commitments/pinned` | List pinned commitments |
| GET | `/api/commitments/completed` | List completed commitments |
| GET | `/api/people` | List people for filtering |
| GET | `/api/commitments/{id}` | Retrieve a commitment |
| PATCH | `/api/commitments/{id}/status` | Change status and record history |
| PATCH | `/api/commitments/{id}/deadline` | Change deadline and record history |
| PATCH | `/api/commitments/{id}/pin` | Pin or unpin a commitment |
| DELETE | `/api/commitments/{id}` | Delete a commitment and its history |
| GET | `/api/commitments/{id}/history` | Retrieve commitment history |
| GET | `/api/statistics` | Dashboard statistics |
| GET | `/api/analytics` | Recent extraction count and weekly activity |
| POST | `/api/evaluation` | Run held-out evaluation; optional LLM flag |

## Tests and evaluation

The pytest suite uses temporary SQLite databases and mocked OpenRouter responses
for isolated tests. It does not call OpenRouter.

```powershell
Set-Location 'C:\path\to\CommitMind'
.\venv\Scripts\python.exe -m pytest
```

The existing integration scripts make real OpenRouter requests:

```powershell
.\venv\Scripts\python.exe test_openrouter.py
.\venv\Scripts\python.exe test_extraction.py
.\venv\Scripts\python.exe test_ai_database.py
.\venv\Scripts\python.exe test_full_pipeline.py
```

The database integration and pipeline scripts save sample records to the
configured SQLite database. To preserve your normal database, set
`COMMITMIND_DB_PATH` to a separate test database before running either script.

Baseline evaluation does not call an external service:

```powershell
.\venv\Scripts\python.exe experiments\evaluate.py
```

To evaluate the held-out examples with actual OpenRouter calls:

```powershell
.\venv\Scripts\python.exe experiments\evaluate.py --with-llm
```

Structured evaluation output is written to
`experiments/results/latest.json`. Results are generated from the dataset at
run time; the project does not claim a pre-measured score.

## Storage and privacy

The default SQLite file is `commitmind.db` in the working directory. Set
`COMMITMIND_DB_PATH` to use another database path. Existing records are kept;
schema changes use additive SQLite migrations. The database, `.env`, uploads,
and generated reports are ignored by Git.

OpenRouter is an external service. Only conversations processed with AI enabled
are sent to that provider. Use synthetic data for public demonstrations.

See [docs/architecture.md](docs/architecture.md) for the application flow and
data model, and [docs/api.md](docs/api.md) for API request and response usage.


<img width="953" height="489" alt="image" src="https://github.com/user-attachments/assets/5d4131e7-f735-4ff7-9e8a-92ae8c00e64e" />
