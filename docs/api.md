# CommitMind HTTP API

The local API base URL is `http://127.0.0.1:8000/api`. OpenAPI and Swagger UI
are available at `/openapi.json` and `/docs`.

## Health

`GET /health`

Returns `{"status":"ok"}`.

## Process chat text

`POST /process`

```json
{
  "chat_text": "30/11/26, 10:30 pm - Rahul: I'll send the report tomorrow.",
  "use_ai": true
}
```

Set `use_ai` to false for local parsing and lifecycle checks without sending the
conversation to OpenRouter. A successful response contains the recognized
message count, extracted commitment count, and up to 500 current commitments.

## Upload a WhatsApp export

`POST /upload?use_ai=true` accepts multipart form data with a `.txt` file field
named `file`. Uploads are limited to 1 MB, must be UTF-8, and are not written to
disk.

## Extract without saving

`POST /extract` accepts the same JSON body as `/process`. It returns
`commitments` and root-level `_metadata`; it does not persist the results.

## Commitment memory

- `GET /commitments?search=report&person=Rahul&status=pending&limit=100&offset=0`
- `GET /commitments?deadline_type=with&is_pinned=true`
- `GET /commitments/search?q=report`
- `GET /commitments/pinned`
- `GET /commitments/completed`
- `GET /people`
- `GET /commitments/{id}`
- `GET /commitments/{id}/history`
- `GET /statistics`
- `GET /analytics`

Status values are `pending`, `completed`, `overdue`, `cancelled`, and `updated`.
Search is parameterized and matches task, person, and evidence.

## Lifecycle updates

`PATCH /commitments/{id}/status`

```json
{
  "status": "completed",
  "reason": "Submitted the final report"
}
```

`PATCH /commitments/{id}/deadline`

```json
{
  "deadline": "Friday",
  "reason": "The review was rescheduled"
}
```

Both operations append a row to `commitment_history`. An unknown ID returns
404; invalid status and request values return 422.

`PATCH /commitments/{id}/pin` accepts `{"is_pinned": true}` to pin a
commitment, or false to unpin it. The setting is stored in SQLite.

`DELETE /commitments/{id}` permanently deletes the commitment and cascades to
its history. The dashboard asks for confirmation before making this request.

`GET /analytics` returns the number of AI-extracted commitments created in the
last seven days and daily pending additions/completions for the current week.
The weekly series uses commitment creation dates and status-history timestamps.

## Evaluation

`POST /evaluation` accepts `{"with_llm": false}` by default. Setting
`with_llm` to true runs real OpenRouter requests against the held-out synthetic
test split and may use provider quota.
