# Troubleshooting

| Symptom | Action |
| --- | --- |
| Launcher says local Python is missing | Follow INSTALLATION.md using an existing supported, approved Python. The launcher never installs software. |
| Browser cannot connect | Run `launch.py --no-browser`; check the printed loopback address and configured port. Do not expose a network listener as a workaround. |
| No local models in selector | Start the existing Ollama application and confirm its loopback endpoint. Install/pull nothing without a separate approved acquisition process. Transcript-only still works. |
| `MODEL_NOT_INSTALLED_LOCALLY` | Choose an already-installed exact model tag. A remote/cloud model is deliberately refused. |
| `LOCALATSN_RUNTIME_REUSE_APPROVAL_REQUIRED` | The machine-specific approval record is absent. Use the documented exact approval workflow; do not fabricate/copy authorization. |
| Runtime hash/path/version error | Stop. Identify changed components against the approved inventory. Do not edit the inventory to make a changed runtime appear approved. |
| `LOCAL_MODEL_HTTP_500` or similar | The local model server rejected the request. Retry after it is idle; check available RAM/VRAM and an approved model/context configuration. Source is retained. No cloud fallback exists. |
| `CONTEXT_BUDGET_EXCEEDED_NO_TRUNCATION` | A request exceeded conservative context sizing. Use a smaller chunk setting or a separately tested context size. Do not truncate the source. |
| `THEMATIC_RECONSTRUCTION_FAILED_TRANSCRIPT_RETAINED` | Mapping was incomplete after bounded retries. Review source, retry, or use another installed model. The saved transcript is available independently. |
| Unassigned review section | The model could not reliably classify those source passages. They remain intact. Human organization review is required. |
| Empty/invalid audio | Check that the selected file has a decodable audio track. A supported extension does not guarantee codec support. No silent transcript is fabricated. |
| `NO_SPEECH_DETECTED_REVIEW_AUDIO_OR_USE_REFERENCE_PROFILE` | Listen locally to confirm audible speech. VAD may miss quiet speech. For a comparison, set `asr_profile` to `reference`, restart, and import as a new job; review its output carefully. No model download is needed. |
| Duration exceeds five hours | Split the original recording into authorized local parts before import. The app rejects overlong media; it does not silently drop the tail. |
| Playback fails but ASR succeeds | Browser codec support differs from PyAV. Use the timestamps/transcript; a browser-supported local media copy can be used separately. |
| PDF font unsupported character | Source/notes JSON is preserved. Installed Arial, Tahoma and Microsoft JhengHei cover tested characters, not universal Unicode/shaping. Supplementary-plane characters fail explicitly; do not accept missing-glyph squares. Font embedding permissions are checked. |
| Corrections show revision conflict | Another tab changed the source. Save your unsaved edits separately if needed, reload, and reconcile. Never overwrite the newer source silently. |
| An interrupted job appears after restart | Saved files are retained. Retry transcription if no source exists, or retry notes/PDFs from saved source. Clean up explicitly when no longer needed. |
| Disk/job limit | Save needed exports, then delete finished jobs. There are at most 30 retained working/history jobs and an upload free-space check. |
| Stop is refused | Cancel or finish the active job first. Closing the browser alone does not stop processing. |

Do not disable browser/OS safeguards, alter security policy or install unreviewed
utilities to work around an error. Reproduce defects with invented material;
never post private recordings, logs, job data or generated exports in public issues.
See [evaluation](../EVALUATION.md) for known qualification limits.
