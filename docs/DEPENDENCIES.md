# External dependency baseline and maintenance candidate

All entries are separately installed and **not bundled**. This is a sanitized
record of existing distribution metadata, not an installation lock, provenance
certification or complete native-binary license audit. See [third-party rights](THIRD_PARTY.md).
The table preserves the historical baseline except the explicitly marked PyAV
maintenance candidate. The active owner runtime has not yet been replaced.

| Distribution | Observed version | Declared license (installed metadata) |
| --- | --- | --- |
| anyio | 4.14.2 | MIT |
| av | 18.1.1 isolated qualification; active historical baseline 18.1.0 | BSD-3-Clause; bundled native libraries have separate terms |
| certifi | 2026.7.22 | MPL-2.0 |
| charset-normalizer | 3.5.1 | MIT |
| click | 8.4.2 | BSD-3-Clause |
| colorama | 0.4.6 | BSD License |
| ctranslate2 | 4.8.1 | MIT |
| faster-whisper | 1.2.1 | MIT |
| filelock | 3.32.3 | MIT |
| flatbuffers | 25.12.19 | Apache 2.0 |
| fsspec | 2026.7.0 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD-3-Clause |
| huggingface_hub | 1.30.0 | Apache-2.0 |
| idna | 3.19 | BSD-3-Clause |
| numpy | 2.5.2 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| onnxruntime | 1.29.0 | MIT License |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause |
| pillow | 12.3.0 | MIT-CMU |
| protobuf | 7.35.1 | 3-Clause BSD License |
| PyYAML | 6.0.3 | MIT |
| reportlab | 5.0.1 | BSD license (see license.txt for details), Copyright (c) 2000-2025, ReportLab Inc. |
| tokenizers | 0.23.2 | Apache Software License |
| tqdm | 4.70.0 | MPL-2.0 AND MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |

Python, LocalASR, Ollama, model weights, Silero VAD and installed Windows fonts
are additional external components described in THIRD_PARTY.md. PyAV may include
FFmpeg/codecs with separate build-dependent terms. A clean dependency resolver
may also require hf-xet and setuptools; historical import exclusions are not
permission to omit declared dependencies from a new installation.

## PyAV correction

PyAV 18.1.0 was withdrawn by its publisher. The selected official corrected wheel
is `av-18.1.1-cp311-abi3-win_amd64.whl`, SHA-256
`2f93f859e0705abe2958889ef08699db44a3ff11964e1bbe2a6beb95a680e248`.
See [official metadata](https://pypi.org/project/av/18.1.1/) and
[upstream release](https://github.com/PyAV-Org/PyAV/releases/tag/v18.1.1).
Only PyAV and the native components inside its wheel change. No other dependency
upgrade is included. Python >=3.11 and faster-whisper 1.2.1's `av>=11` requirement
accept the selected version statically. Targeted native decoding, transcription
and integration checks pass on the existing Python 3.14.3 Windows x64 environment.

The acquired wheel matches its published hash and RECORD; all 72 native files
are unsigned Authenticode. The isolated runtime needs its own explicit approval,
including any accepted signature exception. The owner granted that exact exception
for this qualification; it is not transferable to other installations or hashes.
Do not reuse the baseline approval. Active-runtime replacement is not authorized.
These binaries, inventories, local paths and approval files are not redistributed.
