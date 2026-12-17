# Testing

With an already trusted Python, run the source-only regression suite from the root:

```powershell
python -I -B -S tests/run_tests.py
```

Or use `.venv/Scripts/python.exe` after the no-pip environment setup. The suite uses
only standard-library code, mocks, loopback HTTP and original synthetic inputs.
It does not load ASR/PDF native dependencies or models. Results go to ignored
`work/tests/test-results.json`. The [RC3 release](RELEASE.md) passed **113/113** tests.

`evaluation/fixtures/rc2-workshop-dense-en.json` is original invented text for
boundary/resegmentation regression, not a real recording or private transcript.
Its content and generated timing are not natural-speech accuracy evidence.
The four small Python modules under `evaluation/` retain only pure helpers used
by tests. Private benchmark, acquisition and review-export runners are omitted.
The v1 context-mapping test uses hand-authored synthetic notes in memory instead
of a historical generated document. No model output files are shipped.

`tests/editor_model_tests.js` and `tests/download_ui_tests.js` contain DOM-double
checks for a JavaScript/V8 harness. They are retained as source, not a claim of a
new real-browser pass. Their historical results are listed in EVALUATION.md.
`tests/pdf_unicode.py` is an optional integration suite for a separately approved
LocalASR bridge interpreter/runtime and local font installation. It is not part
of the stdlib command; all eight tests passed against the isolated PyAV maintenance
runtime after its explicit approval. It writes
synthetic output under ignored `work/`; no PDF is included in Git.

After setting up a new machine, use non-sensitive invented input to verify
transcription, corrections, notes editing, mixed PDF/JSON downloads and recovery.
Confirm OFF-history cleanup and ON-history retention, checking that original
inputs and downloaded files remain. Then repeat with internet disconnected using
normal owner controls. This is a recommended installation check, not an instruction
to rerun GPU benchmarks or use private data in development.
