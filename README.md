# LocalAtSN — Audio to Structured Notes

LocalAtSN is an experimental Windows application for **fully local audio/video
transcription and thematic note reconstruction**. It uses LocalASR for timestamped
transcripts and an installed Ollama model to turn speech into detailed, editable
notes. The aim is to retain details, examples, qualifications and disagreements
while removing conversational noise. Generated text can omit or distort meaning.

**0.1.0rc3 — experimental pre-release candidate.** The owner reports successful
real-world functional acceptance, including operation with the internet
disconnected. Status is **GO for supervised personal use**. Formal semantic
qualification is incomplete. This is not a production-readiness claim, a guarantee
of semantic fidelity, or qualification for sensitive clinical use. Architecture
and features are frozen; maintenance is limited to actual defects.

The owner reports that Claude Code completed focused review of the PyAV
dependency correction with **GO WITH CONDITIONS**. Targeted isolated functional
qualification passes. **Publication awaits final owner approval**, after the
corrected LocalASR source is published; everyday runtime use requires separate approval.
See [status](STATUS.md) and [evaluation](EVALUATION.md).

## Features

- Automatic, review-first and transcription-only workflows.
- Local speech recognition, timestamp playback and human transcript correction.
- Notes reconstructed from the saved transcript; retry notes without retranscribing.
- Separate raw/corrected transcripts, AI notes and editable notes draft.
- Local editor with headings, paragraphs, bold/italics, lists, autosave, undo/redo,
  explicit restoration/recovery and PDF preview.
- Independent **Full Transcript.pdf**, **Detailed Structured Notes.pdf**, and JSON
  downloads. PDF regeneration uses saved edits without ASR or model inference.
- Source references, visible fallback/error notices, cancellation and job cleanup.

The interface is English; transcription is not translated and generated documents
are requested in the source language. No speaker diarization or clinical analysis.
References establish traceability, not semantic truth or completeness.

## Installation and startup

This is a **source release**, not a portable installer. Set up the separate
[LocalASR](https://github.com/Liriell-mal/LocalASR) runtime, a local Ollama service
and model, and the machine-specific approval record described in
[Installation](docs/INSTALLATION.md) and [Runtime setup](docs/RUNTIME_REUSE.md).
LocalAtSN itself uses the Python standard library and includes no package installer.
Model/runtime acquisition is a separate setup step; the application never pulls
models or downloads dependencies during startup or use.

Tested configuration: Windows x64, CPython 3.14.3, Intel i7-14700K, RTX 5080
with 16 GB VRAM and approximately 32 GiB system RAM. This is the measured baseline,
not an established minimum. ASR uses Whisper small on CPU. The recommended tested
notes model uses GPU plus CPU/RAM offload; a dense run reached 31.529 GiB
whole-system RAM. Leave substantial free memory and disk space; performance and
fit on other hardware are unqualified. Inputs are limited to five hours and 8 GiB.
The upload preflight reserves input size plus 3 GiB; decoded audio, models and
exports can require more. Dense natural five-hour speech remains unqualified.

After setup, create the app environment using your already trusted Python:

```powershell
python -I -B -S -m venv --without-pip .venv
& '.\Start LocalAtSN.cmd'
```

The launcher opens **http://127.0.0.1:8790**. Keep the local Ollama service running
for notes. To run without opening a browser, or stop an idle instance:

```powershell
& '.\.venv\Scripts\python.exe' -I -B -S launch.py --no-browser
& '.\.venv\Scripts\python.exe' -I -B -S launch.py --stop --no-browser
```

Choose WAV, MP3, M4A, MP4, MOV or MKV (codec support also matters), or import a
canonical transcript JSON. Use **Review first** to correct transcription before
notes generation. Review the final notes against the recording/transcript before
relying on them. See the [user guide](docs/USER_GUIDE.md).

## Local models and recommended configuration

The default tested notes model is `qwen3.8:27b`, Q4_K_M, context **32768**, thinking
off, temperature 0 and seed 42. The tested model digest and runtime are recorded
in [evaluation](EVALUATION.md); a mutable model tag is not an exact reproduction.
`gemma4:12b-it-qat` and `qwen3-vl:8b-instruct-q8_0` were also evaluated locally,
but no model passed every semantic gate. Other installed models may work through
Ollama's structured-output API; their quality and compatibility are unqualified.
Remote/cloud models are rejected. Only locally installed models are offered.

Default ASR is `Systran/faster-whisper-small` with speech-region detection
(`asr_profile: "vad_regions"`). The unchanged LocalASR profile is available as
`"reference"`; VAD can miss quiet speech. The default reconstruction is thematic;
`reconstruction: "extractive"` selects the legacy source-excerpt fallback.
Settings belong in ignored `local.json`; see [configuration](docs/INSTALLATION.md).
Weights, runtimes and fonts are not included or relicensed by this project.

## Measured results and limits

Historical runs on the configuration above, without new GPU benchmarks:

| Workload | Observed time | Qualification limit |
| --- | ---: | --- |
| Service case, 92 synthetic segments | 136.023 s notes processing | Development assessment: 27/27 faithful units; not independent human scoring |
| Dense case, 907 synthetic segments | 978.803 s notes processing | 118/120 faithful units; critical omission and proposal-strength distortion remain |
| Sparse five-hour audio, six short speech excerpts | 34.646 s ASR + 12.011 s notes/PDF | Historical profile test; not five hours of continuous natural speech |

Later dense tests still showed misleading thematic placement and paraphrased
repetition. Self-audit, valid citations and successful processing do not certify
semantic fidelity. Loading can intermittently fail; retries are bounded. The
publication candidate's standard-library suite passes 113 tests; historical PDF
and UI checks and their limits are distinguished in [EVALUATION.md](EVALUATION.md).
The owner's functional/offline acceptance is a reported human observation,
not an independent security audit or formal semantic scoring exercise.

## Privacy and storage

Processing stays on the computer after setup. The app binds to IPv4 loopback,
uses bundled web assets and has no telemetry, CDN, cloud API or cloud fallback.
Python network guards are not an OS firewall for native libraries or Ollama.
Do not expose the app through a proxy, tunnel or network-facing listener.

History is **OFF by default**, but working files persist for recovery until explicit
cleanup. Upload copies, decoded audio, transcripts, notes and exports are plaintext
inside the local job directory. Closing the browser does not erase them or stop
the server. After saving exports, use the version-bound confirmation to clean an
OFF-history job, or explicitly delete it. ON-history jobs remain until deletion.
Cleanup preserves original inputs and downloaded exports. Deletion is not secure
erasure, and the app does not encrypt storage. Keep job data and browser downloads
outside synced folders. See [security and privacy](docs/SECURITY.md).

## Documentation and license

- [Installation](docs/INSTALLATION.md), [runtime setup](docs/RUNTIME_REUSE.md)
- [User guide](docs/USER_GUIDE.md), [notes editor](docs/NOTES_EDITOR.md)
- [Architecture](docs/ARCHITECTURE.md), [CLI/API](docs/API.md)
- [Testing](docs/TESTING.md), [troubleshooting](docs/TROUBLESHOOTING.md)
- [Evaluation](EVALUATION.md), [release review](docs/RELEASE.md)
- [Third-party rights and notices](docs/THIRD_PARTY.md)

Original LocalAtSN code and original synthetic test fixtures use the [MIT license](LICENSE).
LocalASR retains its [original MIT copyright and permission notice](LICENSES/LocalASR-MIT.txt).
Third-party components remain subject to their own terms.
