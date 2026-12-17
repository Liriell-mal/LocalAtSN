# LocalAtSN v0.1.0rc3

[Published on 13 December 2026](https://github.com/Liriell-mal/LocalAtSN/releases/tag/v0.1.0rc3) as an experimental, source-only pre-release for supervised personal use.

| Component | Published source |
| --- | --- |
| LocalAtSN | [v0.1.0rc3](https://github.com/Liriell-mal/LocalAtSN/tree/v0.1.0rc3) at [`b5ce27c`](https://github.com/Liriell-mal/LocalAtSN/commit/b5ce27c8e40037a6cf638616c121f608675838e7) |
| LocalASR | [`590f39d`](https://github.com/Liriell-mal/LocalASR/commit/590f39d384f84f4f9dcff5fe29d257a9022f0a54) with [PyAV 18.1.1](https://github.com/Liriell-mal/LocalASR/blob/590f39d384f84f4f9dcff5fe29d257a9022f0a54/docs/PUBLIC_REPRODUCIBILITY.md) |

## What the tag contains

The tagged source includes the application, first-party browser assets, launch scripts, original synthetic test data, regression tests, public documentation and license notices. The [MIT license](../LICENSE) covers the original source and synthetic fixtures. The [LocalASR notice](../LICENSES/LocalASR-MIT.txt) and [third-party terms](THIRD_PARTY.md) remain separate.

The public repository has its own source-only history. The RC3 tag excludes private recordings and jobs, transcripts from real recordings, generated exports, screenshots, credentials, machine-specific paths and approvals, raw evaluation records, model weights, proprietary fonts, native libraries and runtimes. The synthetic workshop transcript is included intentionally.

The tag preserves the files as they were released. Some documents in that snapshot still describe the pre-publication review. The [GitHub release](https://github.com/Liriell-mal/LocalAtSN/releases/tag/v0.1.0rc3) records publication. Later documentation edits on `main` leave the tagged source unchanged.

## Review and verification

The maintainer reports that Claude Code reviewed the original candidate and the focused PyAV correction, both with **GO WITH CONDITIONS**. After addressing the review conditions and testing the deployed runtime, the maintainer authorized publication. The corrected LocalASR source was published first.

The standard-library suites passed 113/113 tests for LocalAtSN and 70/70 for LocalASR. Targeted tests covered synthetic media decoding, transcription, timestamps and PDF output. Post-update checks included a short synthetic notes export in JSON and PDF. No new semantic benchmark was part of the dependency update.

See [evaluation](../EVALUATION.md) for the test conditions and [project status](../STATUS.md) for open issues. Generated notes still require human review. Two critical errors remain in the dense development assessment. Production readiness and clinical suitability have not been established.

## Use on another machine

This release contains no installer. Follow the [installation guide](INSTALLATION.md) and [runtime checks](RUNTIME_REUSE.md). The maintainer’s authorization to use an exact local runtime, including exceptions for unsigned native files, applies only to that installation. A clean-machine installation of LocalAtSN remains unverified.
