# Architecture

The Python standard-library server and CLI share a serial job engine. Bundled
HTML/CSS/JavaScript run in a local browser. There is no cloud API, agent framework,
database service, vector store, or long-term model memory.

```mermaid
flowchart LR
  A[Local media] --> B[LocalASR child process]
  B --> C[Versioned transcript]
  C --> D[Optional human correction]
  D --> E[Local Ollama reconstruction]
  E --> F[Editable notes and source references]
  C --> G[Transcript PDF and JSON]
  F --> H[Notes PDF and JSON]
```

ASR uses the separate LocalASR runtime, local Whisper small model and speech-region
VAD. ASR exits before notes inference. The reference ASR profile remains selectable.
Original media and raw transcript versions are preserved separately from edits.

The default thematic entry point uses reversible context blocks, dependency-aware
bounded windows, writing/audit passes, label-only paragraph arrangement and
deterministic assembly (`context_blocks.py`, `boundaries.py`, `contextual.py`,
`arrangement.py`). Model calls are sequential and bounded. Complete source spans
remain traceable through IDs/offsets/timestamps. Failed portions have visible
extractive fallback; critical failures preserve the transcript for retry. The
legacy extractive engine is explicitly selectable. No external tools are exposed
to the model. Its self-audit is not independent semantic verification.

`engine.py` coordinates stages, cancellation and recovery. `storage.py` handles
atomic JSON, job paths and bounded cleanup. `schema.py` and `thematic.py` validate
versions/references, not semantic fidelity. `document.py` keeps edited blocks,
the AI original and recoverable edits distinct. `pdf.py` escapes text, checks font
embedding permissions and renders only the saved revision. Exports are protected
against stale transcript/document versions. `server.py` serves loopback HTTP,
same-origin actions and bundled assets. `inference.py` allows only local Ollama
read/inference endpoints and has no model acquisition path.

Architecture and features are frozen for [RC3](RELEASE.md). Maintenance focuses
on confirmed defects. See [project status](../STATUS.md) for known issues.
