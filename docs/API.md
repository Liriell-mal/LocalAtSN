# CLI and canonical interfaces

## Structured Notes Editor endpoints

All writes retain the existing same-origin/Host/CSRF token requirements.

| Endpoint under `/api/jobs/{id}` | Purpose |
| --- | --- |
| `GET /notes-document` | Current document and separate AI original projection |
| `POST /notes-document` | Save `{sha256, blocks}` using the current document hash; server derives provenance and increments revision |
| `POST /notes-preview` | Render only the notes PDF from `{sha256}`; stale requested versions fail |
| `GET /notes-preview` | Inline validated current PDF, same-origin framing only |
| `GET /notes-edited.json` | Saved editor schema, references and modification labels |
| `GET /notes.json` | Unchanged generated notes schema |

Document schema `localatsn.document.v1` includes source/AI hashes, a revision and
blocks. Each block has a stable `id`, `kind` (`heading`, `paragraph`, `bullet`,
`number`), heading `level` (1–3, otherwise 0), `runs` of `{text, bold, italic}` and
`origins` referencing original document block IDs. The server validates IDs and
derives `sources`, `user_modified`, verification labels and removed-original-block
warnings. No HTML is accepted. A valid source link does not verify changed wording.

## Existing CLI and source interfaces

Use the isolated interpreter and entry point so startup hooks are not loaded:

```powershell
& '.\.venv\Scripts\python.exe' -I -B -S run.py models
& '.\.venv\Scripts\python.exe' -I -B -S run.py notes evaluation\fixtures\rc2-workshop-dense-en.json work\my-notes.json --model 'qwen3-vl:8b-instruct-q8_0'
& '.\.venv\Scripts\python.exe' -I -B -S run.py serve --port 8790
```

The `notes` command refuses to overwrite an existing destination. No network
installation or remote model option exists. The `worker` subcommand is internal;
ASR/PDF stages require the existing approved base interpreter, not an arbitrary
venv Python.

## Canonical transcript v1

```json
{
  "schema": "localatsn.transcript.v1",
  "revision": 0,
  "reviewed": false,
  "language": "en",
  "duration": 20,
  "segments": [
    {"id": "s000001", "start": 0, "end": 20, "text": "The cap is 74 euros, not 75."}
  ]
}
```

The engine adds `sha256` over the canonical UTF-8 JSON object without the hash
field, with sorted keys, compact separators and finite numeric values. Timestamps
are seconds. IDs are stable `s` plus six digits, unique within a version. Corrections
must keep every ID and timestamp, increment revision, and identify the expected
previous hash. Imports start a new raw/unreviewed revision regardless of uploaded
review flags. Empty transcripts and over-five-hour durations fail explicitly.

Notes schema `localatsn.notes.v2` includes source hash/revision, draft review status,
prompt version, model identity, reconstructed passages, original references,
provenance, accounting, warnings and measurements. The explicit legacy extractive
engine still emits v1. `atsn.reconstruct.verify(source, notes)` checks integrity and
reference structure; v2 semantic recall and factual consistency remain null.
Source IDs/timestamps remain stable across
future export/UI implementations. The Python interface is deliberately small;
no MCP, external tool calls, chat endpoint or persistent memory is part of it.

## Local HTTP

The UI uses same-origin JSON endpoints. Host must be the exact loopback authority.
POST requires `X-LocalAtSN-Token` from `GET /api/config`; JSON actions require
`Content-Type: application/json`. Upload bodies are streamed binary with an exact
Content-Length. There is no CORS API for foreign websites.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/config` | Local models, default settings, ephemeral request token |
| `GET /api/jobs` | Retained working/history job metadata |
| `POST /api/jobs?name=...&mode=...&model=...&language=...&history=false` | Upload a supported media file or canonical transcript JSON |
| `GET /api/jobs/{id}` | Status and currently valid exports |
| `GET /api/jobs/{id}/transcript.json` or `/notes.json` | Canonical document export |
| `GET /api/jobs/{id}/transcript.pdf` or `/notes.pdf` | Independently download a version-checked PDF |
| `GET /api/jobs/{id}/media` | Current playback copy (upload or decoded WAV), byte ranges until released |
| `POST /api/jobs/{id}/media-preview` | Returns media bytes, count, playback flag and a token for the verified job and files |
| `POST /api/jobs/{id}/release-media` | Requires `confirmed: true` and fresh preview `token`. Retains documents and removes working media only |
| `POST /api/jobs/{id}/correct` | `{ "sha256": "expected", "texts": { "s000001": "edited text" } }` for every segment |
| `POST /api/jobs/{id}/retry` | Retry from saved source; `pdf_only: true` skips notes regeneration |
| `POST /api/jobs/{id}/cancel` | Cancel the owned active stage |
| `POST /api/jobs/{id}/history` | Set explicit boolean `enabled` |
| `GET /api/jobs/{id}/notes-document` | Current editable document and separate AI original |
| `POST /api/jobs/{id}/notes-document` | Save `blocks` against the current document `sha256` |
| `POST /api/jobs/{id}/notes-preview` | Regenerate PDF from saved document `sha256`, without ASR/LLM |
| `GET /api/jobs/{id}/notes-preview` | Inline current PDF; stale versions are rejected |
| `POST /api/jobs/{id}/confirm-export` | Requires `exports_saved: true`, current `source_sha256`, `document_sha256` (null if no notes), and viewed Boolean `history`. OFF requires the preview token as `media_token` if media remains and removes the job. ON keeps documents and releases media only if a fresh `media_token` is supplied |
| `POST /api/jobs/{id}/cleanup` | Legacy action for jobs without media. Requires `exports_saved: true` |
| `POST /api/jobs/{id}/delete` | Explicit job deletion |
| `POST /api/shutdown` | Stop an idle server |

This is a trusted single-user local API, not an authenticated public service.
Do not expose it on a network or treat the ephemeral request token as protection
against another malicious process running under the same account.
