# Third-party components and rights

The root MIT license applies to original LocalAtSN code, documentation and original
synthetic fixtures. It does not relicense dependencies, model weights, fonts or
recordings. This source-only candidate bundles no third-party implementation,
native library, runtime, model weight, font file or audio asset. Web assets are
first-party source with system font names, not hosted font binaries.

## LocalASR attribution

LocalAtSN integrates with [LocalASR](https://github.com/Liriell-mal/LocalASR),
Copyright (c) 2026 **Marie-Ange_Lozes**, MIT. Its complete original notice is
preserved in [LICENSES/LocalASR-MIT.txt](../LICENSES/LocalASR-MIT.txt). Verified on
2026-12-13 against the [canonical pinned upstream license](https://github.com/Liriell-mal/LocalASR/blob/12f6cce75c77ed930f47f6a6686763db276bbc34/LICENSE),
Git blob `f411c2caaee526c32e0b326c3a3bc1a88923a140`.
LocalASR source, settings and runtime were not modified or bundled.

## Compatibility and redistribution boundary

MIT permits this original source release with its copyright/permission notice
retained. LocalASR's MIT grant is compatible with integration while preserving
its separate attribution. Referencing externally installed MIT, BSD, Apache,
Python-licensed or MPL components does not turn them into LocalAtSN MIT code.
The candidate does not redistribute those components, so their distribution
notices/source obligations are not replaced by the root license. Any future
binary bundle needs its own complete component/build review and applicable
licenses, notices and source offers. No such bundle is approved here.

Important separate cases:

- PyAV's BSD license does not establish redistribution rights for its bundled
  FFmpeg/codecs. FFmpeg licensing depends on the actual build; see
  [FFmpeg's official legal guidance](https://ffmpeg.org/legal.html).
- Certifi and parts of tqdm declare MPL terms. They remain external; no MPL
  covered files are copied, modified or distributed in this candidate.
- NumPy/Pillow and native wheels may contain additional licensed components.
  Installed metadata alone is not a complete binary redistribution audit.
- Windows fonts are proprietary. No TTF/TTC/OTF/WOFF files are included. The PDF
  exporter reads installed fonts and rejects embedding flags that do not permit
  its editable/subset output. [Microsoft's font FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq#document-embedding)
  distinguishes permitted document embedding from font redistribution; the
  [OpenType fsType specification](https://learn.microsoft.com/en-us/typography/opentype/spec/os2#fstype)
  defines the flags. Existing fonts are not granted new redistribution rights.

## Separately installed software

The [sanitized dependency inventory](DEPENDENCIES.md) lists all 26 distributions
observed in the historical LocalASR runtime. Its versions/license declarations
come from existing installed metadata, not proof of historical acquisition or
verification of every native file. They are **not an installation lock file**;
LocalASR's public setup can require additional resolver dependencies.

Canonical license references checked for this review include
[faster-whisper v1.2.1, MIT](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/LICENSE),
[CTranslate2, MIT](https://github.com/OpenNMT/CTranslate2/blob/master/LICENSE),
[Silero VAD, MIT](https://github.com/snakers4/silero-vad/blob/master/LICENSE), and
[Ollama, MIT](https://github.com/ollama/ollama/blob/main/LICENSE).
The tested Python was CPython 3.14.3 and final tested Ollama was 0.40.21.
Their executables are external; this review downloaded or executed no new software.

## Models

Official model cards checked on 2026-12-13:

| External model | Declared license | Canonical evidence |
| --- | --- | --- |
| Systran/faster-whisper-small | MIT | [SYSTRAN model card](https://huggingface.co/Systran/faster-whisper-small) |
| Qwen/Qwen3.8-27B | Apache-2.0 | [Qwen model card](https://huggingface.co/Qwen/Qwen3.8-27B) |
| Qwen/Qwen3-VL-8B-Instruct | Apache-2.0 | [Qwen model card](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct) |
| google/gemma-4-12B-it | Apache-2.0 | [Google model card](https://huggingface.co/google/gemma-4-12B-it) |

Ollama quantizations used in historical tests are described in EVALUATION.md and
the README. Current tags/cards do not prove that already-installed bytes have
that provenance. No weights or projectors are redistributed, and no model was
downloaded for publication preparation. Users must review the exact model and
distribution's terms separately; do not infer one model's terms from its family.

## Test material

Included test text is original synthetic material covered by this project's MIT
license. The dense workshop fixture is invented; no real person, meeting,
recording, donor record or patient is represented. Notes used in unit tests are
hand-authored values or mocked results created in memory.

Historical qualification used public audio from upstream tests, but repository
licensing alone did not establish asset-specific recording rights. All such
audio, derived transcripts/notes and generated documents are excluded, as are
private owner acceptance materials. Only sanitized aggregate measurements are
reported. This boundary avoids asserting uncertain redistribution rights.
