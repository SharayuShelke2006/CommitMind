# CommitMind architecture

## Request flow

The React/Vite dashboard sends chat text or `.txt` uploads to FastAPI. The
backend validates the request and parses WhatsApp message headers while keeping
message order and multiline bodies. AI extraction is opt-in and uses the
existing `extract_commitments(messages)` entry point. Its JSON is validated
before the commitments and OpenRouter metadata are saved.

The processing pipeline then examines follow-up messages for unambiguous
completion, cancellation, and deadline-revision evidence. Completion requires
a positive completion statement, the matching sender, and task evidence;
ambiguous matches are left unchanged. Deadline expressions are interpreted only
when a supported date or relative expression can be resolved. Pending
commitments with reliably parsed dates before today are marked overdue.

## Persistence

`commitments` retains the existing records and original columns. Startup
migrations add missing provenance, confidence, context, update-time, and pin
columns. `commitment_history` records status and deadline changes, with a
foreign key back to the commitment. Deleting a commitment also removes its
history after explicit user confirmation. No startup process drops or
recreates existing tables.

The original tuple-returning `get_all_commitments()` function remains for
existing scripts and completion detection. API-oriented helpers return named
fields for filtering and JSON responses.

## External data

The API stores parsed/extracted commitments in local SQLite. Uploaded files are
read in memory, size-limited, and not persisted. When AI extraction is enabled,
the conversation is sent to OpenRouter; the provider and actual response model
are saved with each commitment. AI-disabled processing does not import or call
the extraction provider.

## Evaluation

`dataset/commitment_dataset.json` contains synthetic labeled examples with
explicit train/test membership. `experiments/evaluate.py` scores the
rule-based baseline on the held-out test split. Its optional `--with-llm`
switch makes real OpenRouter calls and reports the measured provider/model,
latency, accuracy, precision, recall, F1, confusion matrix, and classification
report. Each run writes a structured JSON artifact under
`experiments/results/`.
