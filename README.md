# LocalAtSN

**LocalAtSN (Local Audio to Structured Notes)** turns audio and video recordings into timestamped transcripts and editable notes organized by topic. It runs on Windows and works offline after setup.

I built LocalAtSN as a personal project to help me revisit long conversations. When a subject comes up several times, I want to read the discussion in one place and still be able to check the original wording.

> **Was that a suggestion or a decision?**
>
> Follow a reference in the notes to the transcript, then click the timestamp to replay that part of the recording.

[Experimental pre-release v0.1.0rc3](https://github.com/Liriell-mal/LocalAtSN/releases/tag/v0.1.0rc3) · [Installation](docs/INSTALLATION.md) · [User guide](docs/USER_GUIDE.md) · [MIT license](LICENSE)

## Update 2 — Media storage cleanup

Finished jobs used to keep both the uploaded recording and a decoded audio
file. Large video imports could fill the drive over time. After verifying the
saved results, LocalAtSN normally keeps just one file for playback. Failed or
interrupted jobs retain their recovery files.

**Existing jobs are never cleaned up automatically.** Open **Exports & storage**
and select **Preview media cleanup** to see how much space you can recover.
If you confirm, you lose playback for that job but keep its transcript, notes,
PDFs and the original recording outside LocalAtSN.

Previous update · [Update 1 — PyAV 18.1.1](STATUS.md)

## From recording to notes

[LocalASR](https://github.com/Liriell-mal/LocalASR) transcribes the recording on your computer. A local language model running through Ollama uses the saved transcript to group related points, examples, objections and open questions.

![Choose Automatic, Review first or Transcript only, then select the recording language and local model](docs/images/workflow-selection.webp)

- **Automatic** generates the transcript, notes and PDFs in one run.
- **Review first** lets you replay, correct and validate the transcript before generating notes.
- **Transcript only** produces a timestamped transcript without Ollama.

Open WAV, MP3, M4A, MP4, MOV or MKV files (codec support varies), or import a [compatible JSON transcript](docs/API.md#canonical-transcript-v1). The interface is in English. LocalAtSN transcribes speech in the original language and asks the model to write the notes in that language.

## Review and edit

In **Structured notes**, jump to a section, edit a passage or move a paragraph. The [editor](docs/NOTES_EDITOR.md) saves your draft locally. **View AI Original** shows the generated text without replacing your edits.

![Structured notes editor with section navigation, formatting, original notes and PDF preview controls](docs/images/notes-editor-controls.webp)

Rewording a passage clears its source links. You can still search the transcript and replay the recording.

## Export and storage

Export the **full transcript** and your **edited notes** separately as PDF or JSON. The original AI notes are available as a separate JSON file. You can update a PDF from saved edits without rerunning either model.

<details>
<summary>See the export and local storage controls</summary>

![Separate PDF and JSON downloads for notes and transcript, with local history and cleanup controls](docs/images/exports-and-storage.webp)

</details>

**History is off by default.** Closing the browser leaves working files on disk. After downloading your files, choose **Confirm exports and remove job**. Your original recording and downloads stay in place. With history on, the job remains until you delete it.

New recordings normally keep one playback file after verified processing.
Confirming exports for a new recording also releases playback, even with history
on. Use **Preview media cleanup** to check how much space you can free while
keeping the documents in a finished job. This works for older jobs too.

## What testing showed

I tested the workflow with the internet disconnected. [RC3](docs/RELEASE.md) also passed 113 automated regression tests.

In a separate test, an AI coding assistant compared the notes with 120 points selected in advance from a [6,349-word synthetic workshop transcript](evaluation/fixtures/rc2-workshop-dense-en.json). It judged **118 of 120** points faithfully preserved. Both errors were critical.

| Original wording | What changed in the notes |
| --- | --- |
| “We haven't selected alarm thresholds yet.” | The notes omitted this caveat. |
| “We could publish only aggregate counts…” | The notes turned a proposal into a plan. |

That count applies to one transcript. [Independent human evaluation of note fidelity](EVALUATION.md) remains incomplete. **Check names, commitments and decisions against the source.** LocalAtSN does not identify speakers. The model can attribute a statement to the wrong person.

## Install and run

This is a **source release**. Follow the [installation guide](docs/INSTALLATION.md) for Python, LocalASR, Windows fonts and [runtime approval](docs/RUNTIME_REUSE.md). Generating notes also requires Ollama and a local model. LocalAtSN never downloads models or dependencies.

After setup, run these commands in PowerShell from the LocalAtSN folder.

```powershell
python -I -B -S -m venv --without-pip .venv
& '.\Start LocalAtSN.cmd'
```

Next time, double-click **Start LocalAtSN.cmd**. Your browser opens at `http://127.0.0.1:8790`.

<details>
<summary>Tested hardware, models and input limits</summary>

The [test machine](EVALUATION.md) ran Windows x64 and CPython 3.14.3 on an Intel i7-14700K with 32 GiB RAM and an RTX 5080 with 16 GB VRAM. Whisper `small` ran on the CPU. The default notes model, `qwen3.8:27b`, used both GPU and system memory.

System RAM usage approached 32 GiB in the workshop test. Minimum requirements remain unknown. Inputs are limited to 8 GiB and five hours. Continuous five-hour speech remains untested.

</details>

## Privacy and project status

The app listens on `127.0.0.1` and has no telemetry or cloud fallback. Working files are stored in plaintext. Keep them outside synced folders. Cleanup does not securely erase data. See [security and privacy](docs/SECURITY.md).

[Version 0.1.0rc3](STATUS.md) was published on 13 December 2026 for supervised personal use. Installation on a clean machine, production use and clinical use remain unvalidated.

If model loading fails, retry from the saved transcript. **Export your edits before restoring the AI original and regenerating notes.** This sequence can remove the recovery copy.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) · [CLI and API](docs/API.md) · [Dependencies](docs/DEPENDENCIES.md)
- [Testing](docs/TESTING.md) · [Evaluation](EVALUATION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

## License

LocalAtSN’s original code and synthetic test data are released under the [MIT license](LICENSE). LocalASR retains its [original MIT notice](LICENSES/LocalASR-MIT.txt). [Third-party components](docs/THIRD_PARTY.md) keep their own licenses.
