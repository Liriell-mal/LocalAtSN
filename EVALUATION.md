# Evaluation and reported human acceptance

## Release and scope of testing

[Version 0.1.0rc3](https://github.com/Liriell-mal/LocalAtSN/releases/tag/v0.1.0rc3) was published on 13 December 2026 for supervised personal use. The maintainer reports successful use on real recordings, including operation with the internet disconnected. No independent reviewer examined private recordings for this report. Correction times, per-workflow scores and independent human ratings were unavailable for that acceptance test.

The following checks address different aspects of the [release](docs/RELEASE.md).

- **Application behavior.** The RC3 source passed the standard-library regression suite. The maintainer also completed the functional and offline checks described above.
- **Runtime compatibility.** The maintainer approved the move to PyAV 18.1.1 after isolated qualification. Checks on the updated installation covered transcription, timestamp integrity, transcript PDF and a short synthetic notes export in JSON and PDF. Each new installation requires [its own runtime approval](docs/RUNTIME_REUSE.md).
- **Fidelity of the notes.** The historical evaluations below still contain critical errors. Independent human scoring remains incomplete. The dependency update did not repeat the semantic evaluation.

The maintainer reports that Claude Code reviewed the initial candidate `7b5506f` and the focused dependency correction `95ce907`, both with **GO WITH CONDITIONS**. The maintainer authorized publication once those conditions were addressed. Architecture and features remain frozen, with maintenance limited to confirmed defects.

## Targeted PyAV 18.1.1 functional qualification

The PyAV 18.1.1 wheel matched the published SHA-256 and its RECORD entries. All 72 native files lacked Authenticode signatures. The maintainer explicitly accepted the exception for these exact files and withdrew the additional OS filesystem isolation requirement for this test. See the [dependency record](docs/DEPENDENCIES.md) for the artifact and scope of approval.

- Nine synthetic decode cases pass: WAV/MP3/MP4/MOV with a tone and with locally
  generated invented speech, plus a valid six-channel film-order MOV. The custom
  channel order FL/FC/FR/BL/BR/LFE is verified after reopening the file.
- Four real LocalASR transcription/export cases pass with the existing Whisper
  small model and CPU profile. The invented 12.46-second sentence produces four
  valid timestamped segments; JSON/SRT/TXT preserve text/timing, PDF exports succeed,
  and source/raw files remain unchanged.
- Both LocalAtSN bridge profiles, reference and vad_regions, pass real ASR,
  canonical JSON validation and transcript PDF export. VAD finds one speech region.
- Eight native Unicode/PDF regressions pass. The standard-library suites remain
  70/70 for LocalASR and 113/113 for LocalAtSN.
- Loaded isolated native runtime files match the authorized inventory; no old
  runtime, external FFmpeg executable or excluded package is loaded. Python
  network guards report no attempted network operation in the six ASR cases.

Tests used non-administrator execution, offline settings and invented data only.
They are normal functional checks, not vulnerability reproduction, exploit testing,
semantic benchmarks, GPU benchmarks or a clean-machine qualification. The owner
accepted the residual risk of ordinary process execution; no restrictive OS
filesystem sandbox or comprehensive native network monitoring is claimed.

## Historical measured configuration

Windows x64; Intel i7-14700K; RTX 5080 (16,303 MiB reported VRAM); approximately
32 GiB system RAM; CPython 3.14.3. ASR: LocalASR, CPU `int8_float32`,
`Systran/faster-whisper-small`, revision
`536b0662742c02347bc0e980a01041f333bce120`, default speech-region profile.
Final targeted notes runs used Ollama **0.40.21** (earlier runs used 0.40.19),
`qwen3.8:27b`, 27.3B Q4_K_M, context 32768, thinking off, temperature 0, seed 42.
Tested model digest:
`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`.
Tags can change; current downloads are not certified to match these observations.

## Targeted semantic evaluation — 2026-12-04

| Original synthetic case | Notes seconds | Peak GPU MiB | Peak whole-system RAM GiB | Faithful units | Positional gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Service, 92 ASR-shaped segments | 136.023 | 15,504 | 23.933 | 27/27 | 0 percentage points |
| Dense, 907 ASR-shaped segments | 978.803 | 15,734 | 31.529 | 118/120 | 4.167 percentage points |

The [synthetic workshop transcript](evaluation/fixtures/rc2-workshop-dense-en.json) contains 6,349 words across 60 source segments. The dense test used 907 shorter segments. The two affected passages can be found in the original file under `s000010` (alarm thresholds) and `s000038` (publishing aggregate counts).

Both runs completed without fallback or processing warnings. These are development
coding-agent assessments against 147 frozen units, **not independent human review**.
The sources are synthetic, so ASR errors are excluded. Resource peaks include other
applications and do not establish isolated model memory requirements.

The dense notes omitted that alarm thresholds were still undecided (u020) and
presented a proposal to publish only aggregate counts as a plan (u076). A source qualification
was placed under an unrelated acoustic topic. A prior brochure/throughput
qualification defect (u043) and network/power-switch wording error were corrected
in this sample. The service output added a minor unsupported assurance. These
results do not prove zero critical loss or universal factual consistency.

Provisional development readability/coherence/redundancy scores: service 4/4/4,
dense 4/3/3. Dense prose repeated an explanation and retained conversational
framing. Human semantic scores and review/correction time remain unmeasured.

Twenty historical alternating cold-load trials: context 32768 succeeded 10/10
on the first attempt; context 24576 succeeded 9/10 first attempt and 10/10 with
bounded recovery. Later generation still needed two or three loading attempts.
An intermittent CUDA shared-object initialization failure remains unresolved.
Cold means absent from Ollama residency, not cleared operating-system file cache.
These observations do not establish general loading reliability.

## Historical functional and performance evidence

- Final accepted development baseline: 113/113 standard-library tests; 8/8 real
  Unicode PDF tests; 10 editor and 13 download/UI checks in V8 with DOM doubles.
  DOM doubles are not real browser interaction. Two isolated HTTP jobs exercised
  real PDF/JSON export; four synthetic jobs covered history cleanup/retention,
  explicit deletion and preservation of unrelated files. These are prior results.
- Prior real-Chrome testing reproduced and repaired a download-link polling race,
  checked repeated mixed exports, visible errors, and explicit history cleanup.
  The latest automated browser startup failed before navigation. The later owner
  reports successful functional acceptance; no new automated browser pass is claimed.
- A sparse five-hour audio fixture with only six short excerpts completed after
  the speech-region repair: **34.646 s ASR + 12.011 s notes/PDF**, 12 segments,
  final timestamp 17,999.944 s, peak ASR working set 3.69 GiB. No silence-only
  text segment remained. The previous profile emitted text during digital silence.
  This sparse test does not qualify five hours of continuous natural speech.
- A historical 203.283-second lecture integration test took **42.587 s** in the
  repaired profile: ASR 20.679 s, transcript PDF 2.207 s, notes 16.879 s, notes PDF
  2.280 s. This used an earlier notes configuration; it is not a Qwen27 performance
  promise. No independently scored word-error rate was established.

Public audio rights were not established sufficiently for redistribution. No
audio, derived transcript, generated note, PDF, screenshot or raw model output
from those experiments is included in the release. Aggregate numbers are historical
observations retained in the private development record, not rerun benchmarks.

## RC3 source checks

The **0.1.0rc3** source tree passed **113/113** standard-library regressions
using isolated Python (`-I -B -S`). Tests cover origins/hosts/tokens, path handling,
external Python networking, transcript hashes, reference validation, versioned
exports, editing/recovery, bounded retries and job cleanup. This suite uses
synthetic data and mocks. Native ASR and notes checks ran separately. No new
GPU benchmark was performed for release.

One test's dependence on a historical generated document was replaced by a
hand-authored v1 context-mapping compatibility fixture. Four evaluation modules
contain only the pure helpers required by tests; private review/benchmark runners
are omitted. The original dense synthetic source remains as a regression fixture.
Test output is written to ignored `work/`. See [testing](docs/TESTING.md).

## Qualification gates

| Gate | State |
| --- | --- |
| Real-world functional use, disconnected internet | Passed as reported by owner, 2026-12-13 |
| Supervised personal use | GO, owner decision |
| At least 98% semantic information recall | Formal independent qualification incomplete; development counts alone are insufficient |
| Zero critical omissions/major distortions | Not met in the dense development assessment |
| Readability/coherence at least 4/5 | Formal human scoring incomplete; dense coherence rated 3/5 in development |
| Structurally valid references/timestamps | Automated checks; not semantic support certification |
| Dense natural five-hour ASR/notes | Unqualified |
| Clean-machine LocalAtSN installation | Unverified for RC3 |
| Security or clinical certification | Not claimed |
| Publication review | Maintainer reports Claude Code GO WITH CONDITIONS. Conditions addressed and RC3 published on 13 December 2026. |
| PyAV 18.1.1 dependency correction | Approved and activated on the maintainer’s machine. Targeted qualification and post-update checks passed. |
