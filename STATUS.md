# LocalAtSN project status

[**v0.1.0rc3**](https://github.com/Liriell-mal/LocalAtSN/releases/tag/v0.1.0rc3) was published on **13 December 2026** as an experimental, source-only pre-release under the [MIT license](LICENSE).

The maintainer uses LocalAtSN for **supervised personal use** and reviews generated notes against the source. Architecture and features are frozen. Maintenance focuses on confirmed defects.

## What has been tested

- The maintainer tested the workflow on real recordings, including operation with the internet disconnected.
- The release passed 113 standard-library regression tests. Checks covered transcript integrity, editing, exports, recovery and cleanup.
- The maintainer activated the corrected [LocalASR runtime](https://github.com/Liriell-mal/LocalASR/tree/590f39d384f84f4f9dcff5fe29d257a9022f0a54) with PyAV 18.1.1. Post-update checks with synthetic input covered transcription, timestamps, transcript PDF and a short notes export in JSON and PDF.

These results apply to the tested setup. See the [release record](docs/RELEASE.md) for the exact source revisions and [evaluation](EVALUATION.md) for the methods and limits.

## What still needs human review

In a development assessment of one synthetic workshop, a coding agent judged that the notes preserved 118 of 120 predefined details. The notes omitted that alarm thresholds were still undecided and described a proposal as a plan. The zero-critical-error criterion remains unmet.

Check names, responsibilities, conditions, objections and decisions against the transcript and recording. A citation locates the source passage. It cannot establish that the generated wording is faithful.

Independent human evaluation of note fidelity, readability and coherence remains incomplete. Continuous five-hour speech, fresh installations, production use and clinical use have not been validated.

## Known issues in RC3

- **Model loading.** CUDA can fail intermittently when Ollama starts the notes model. If generation stops, retry from the saved transcript. See [troubleshooting](docs/TROUBLESHOOTING.md).
- **Editing.** Export your draft before restoring and regenerating AI notes. That sequence can remove the recovery copy.
- **Downloads.** A stalled PDF transfer can delay other actions for up to 120 seconds.
- **Version display.** The [interface footer](web/index.html) and [config endpoint](atsn/server.py) still say `0.1.0rc1` in the RC3 source. The [package version](atsn/__init__.py) and [release tag](https://github.com/Liriell-mal/LocalAtSN/tree/v0.1.0rc3) identify RC3.

## Running it on another computer

Follow the [installation guide](docs/INSTALLATION.md) and review the [runtime inventory and approvals](docs/RUNTIME_REUSE.md) for that computer. The maintainer’s approval and exceptions for specific unsigned files apply only to the reviewed local installation. Working data is stored in plaintext until [cleanup](docs/SECURITY.md#storage-and-deletion).
