# Installation and configuration

LocalAtSN is Windows-focused source software, not a self-contained executable.
The tested baseline is Windows x64, CPython 3.14.3, CPU Whisper small, Ollama
0.40.21, RTX 5080 16 GB and approximately 32 GiB RAM. Smaller configurations,
other operating systems and a fresh LocalAtSN installation are not qualified.
The dense notes workload nearly filled the measured system RAM.

## Prepare the separate components

1. Obtain Python from the [Python Software Foundation](https://www.python.org/).
   Use an installation whose origin and integrity you trust. No installer is included.
2. Obtain the corrected LocalASR source from its
   [canonical repository](https://github.com/Liriell-mal/LocalASR).
   Required correction commit: `590f39d384f84f4f9dcff5fe29d257a9022f0a54`.
   Follow the [runtime setup guide at that exact commit](https://github.com/Liriell-mal/LocalASR/blob/590f39d384f84f4f9dcff5fe29d257a9022f0a54/docs/PUBLIC_REPRODUCIBILITY.md),
   including its valid `requirements.txt` / `requirements-lock.txt`, PyAV
   `18.1.1` wheel hash, remaining advisories and separate download precautions.
   The owner reports completed Claude Code focused review with GO WITH CONDITIONS.
   This LocalAtSN candidate must not be published until that corrected LocalASR
   commit and guide are publicly reachable. It is local-only during preparation.
   Prepare and review the separate dependency/model inventory and runtime approval;
   a Git checkout alone provides neither dependencies nor model weights.
   The historical `12f6cce` baseline pins withdrawn PyAV 18.1.0; do not install it.
   Targeted isolated qualification is complete, but clean-machine installation
   remains unqualified. The owner's qualification grant is not everyday-use
   authorization and is not transferable to another installation.
3. Keep LocalASR and LocalAtSN as sibling directories, or set `localasr` in
   LocalAtSN's ignored `local.json`. LocalASR must provide
   `runtime/independent/local.json`, `inventory.json` and its own approved runtime.
4. Install Ollama separately from [its publisher](https://ollama.com/download/windows)
   and prepare a local model under its own license. Keep the service on
   `127.0.0.1:11434`. Transcript-only processing does not need a notes model.
   Setup can require internet; app operation does not. LocalAtSN has no pull command.
5. Use lawfully installed Windows Arial fonts. Tahoma and Microsoft JhengHei are
   optional glyph fallbacks. Fonts are not bundled. Missing glyphs or prohibited
   embedding cause explicit errors; JSON remains available.
6. Follow [runtime authorization](RUNTIME_REUSE.md) for this machine's exact
   LocalASR path/inventory. Do not copy another machine's approval or bypass checks.

If your environment requires approval before executing acquired software, review
the exact artifacts, transitive native libraries, hashes and signatures before
installation or imports. Nothing in this guide authorizes bypassing those rules.
Existing installations alone do not prove original download provenance.

## App environment and startup

From the LocalAtSN source directory, with an already trusted Python on PATH:

```powershell
python -I -B -S -m venv --without-pip .venv
& '.\Start LocalAtSN.cmd'
```

The app environment needs no pip packages. ASR/PDF use the separately configured
LocalASR interpreter in a child process. The browser opens `http://127.0.0.1:8790`.
To stop an idle instance, use **Stop application** or:

```powershell
& '.\.venv\Scripts\python.exe' -I -B -S launch.py --stop --no-browser
```

## Settings

Defaults are centralized in `atsn/config.py`. Optional `local.json` can contain:

```json
{
  "model": "qwen3.8:27b",
  "context": 32768,
  "reconstruction": "thematic",
  "chunk_chars": 3000,
  "model_timeout": 300,
  "asr_profile": "vad_regions",
  "ollama_port": 11434,
  "port": 8790
}
```

The default `localasr` is the sibling LocalASR directory; `data_dir` is the app's
`job_data` directory. Override either with a local absolute directory appropriate
to your machine, outside synced storage. JSON backslashes must be doubled, or use
forward slashes. Never commit your local paths or approval record.

Context accepts 4096–32768; ports 1024–65535. `chunk_chars` is a historical name
for a UTF-8 byte budget (1000–12000), not a precise token count. Oversized model
requests fail rather than silently truncating. Model fit depends on RAM, VRAM and
KV cache, not just the advertised context maximum. Default Qwen27 uses offload;
the 16 GB GPU does not hold the complete observed model/context footprint.

`asr_profile` is `vad_regions` or `reference`; `reconstruction` is `thematic` or
`extractive`. Only installed local models are offered. The Ollama host is fixed
to loopback, and cloud/remote models are rejected. Restart after settings changes.

Upload formats are WAV/MP3/M4A/MP4/MOV/MKV plus canonical transcript JSON. Maximum
audio duration is five hours; maximum media upload is 8 GiB. Provide space for
models, upload copies, decoded audio and outputs. The upload free-space check
requires input size plus 3 GiB but cannot guarantee enough space for every stage.

After setup, test with invented non-sensitive material, then repeat disconnected
from the internet. This release's owner acceptance applies to the owner's setup,
not every installation. The PyAV correction acquired one official wheel and
qualified an isolated runtime on short synthetic inputs. No clean-machine
installation or new hardware benchmark has been completed.
