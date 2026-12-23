# Security and privacy

LocalAtSN is for a trusted person using their own Windows account. It is not a
multi-user service or a sandbox against malicious same-user processes, a
compromised Ollama runtime, administrators or native decoder exploits.

## Application controls

- The HTTP listener binds to `127.0.0.1`. Host, Origin and cross-site checks reject
  foreign browser requests; mutations require an unpredictable process token.
  No CORS grants are sent. The token is not authentication against local malware.
- CSP restricts scripts, styles, connections and media to local resources. Browser
  text is inserted using `textContent`/form values, not interpreted as HTML. Only
  the PDF preview permits same-origin framing. No remote assets or telemetry.
- Ollama requests use literal loopback with an endpoint allowlist, no environment
  proxies, cloud fallback, model pulls or tool execution. Python audit hooks block
  external sockets/DNS; offline environment flags precede third-party imports.
- Job IDs/paths are validated; UNC, symlink/junction and recognized synced paths
  are rejected. Cleanup checks the owned job tree before deletion. Uploads are
  size-bounded with a free-space check; native decoding still processes untrusted media.
- Transcript hashes, document revisions and PDF sidecars reject stale versions.
  These hashes are not signatures against a malicious local user. Source references
  cannot guarantee that generated wording is faithful or complete.
- Editor input uses an allowlisted block/run schema and plain-text paste. PDF text
  is escaped. Provenance is derived by the server, not trusted from the browser.
  The model's output has no executable, filesystem or external-tool pathway.

These controls are **not an OS-wide egress firewall**. Separate Ollama/native code
is not fully contained by Python hooks. The owner reports successful disconnected-
internet operation on 2026-12-13; no independent native-code security audit is claimed.
Keep the app and Ollama on loopback. Do not use tunnels or port forwarding.

## Storage and deletion

Working files contain plaintext media copies, decoded audio, raw/corrected
transcripts, AI notes, edited notes, recovery state, exports and metadata. History
is OFF by default, but files remain after tab closure, interruption or server stop.
Explicit confirmation that exports were saved removes the current OFF-history
job; ON-history jobs remain until deletion. Confirmation checks the versions the
user saw. A download request alone never triggers cleanup. Maximum retained job
count is 30, with no automatic expiry.

Only new uploads receive a file ownership record. Once the saved results pass
verification, the app normally keeps one playback file. Older recordings require
manual cleanup. The media preview binds confirmation to the selected job, its
documents and the file identities. Confirming exports for new recordings also
releases playback when history is on. Failed jobs retain their recovery files.

Cleanup preserves original media and browser downloads. Deletion is not secure
erasure. LocalAtSN does not encrypt disk data. Browser/OS caches, backups and synced
download folders may retain copies. Keep job data and exports outside cloud sync;
the app cannot enforce the browser's download destination. Edited text is not
stored in browser localStorage/sessionStorage. HTTP responses use `no-store`.

Request logging is disabled. User/model text is not intentionally logged; worker
errors use bounded codes. Runtime diagnostics may contain technical state and
must remain private. Never attach job data, approval files, logs, screenshots or
recordings to a public issue. Reproduce defects with invented material.

## Publication checks and limits

The [RC3 release](RELEASE.md) used an explicit source allowlist and separate
source-only history. The review covered files and commit metadata, including
credentials, personal paths, private configuration, generated documents, binaries,
model and font files, runtimes, Git links and submodules. Automated checks cannot
prove the absence of every secret. The maintainer reports a focused independent
review with GO WITH CONDITIONS and authorized publication after those conditions
were addressed. Runtime approvals remain specific to each installation.

The 113-test standard-library suite includes origin/Host/token enforcement,
traversal and malformed input rejection, external Python network denial, tampered
source/reference checks, stale exports and bounded cleanup. It does not certify
native dependencies, resistance to every malformed codec, or clinical suitability.
The dependency correction subsequently acquired the official PyAV 18.1.1 wheel
and statically checked its hash, RECORD and signatures. Exact-artifact signature
exceptions were explicitly approved before targeted native qualification passed.
The owner withdrew the extra OS filesystem confinement requirement for these tests;
this is not a native sandbox certification. No GPU benchmark was added. Dependencies remain
separately installed/licensed; this review is not a blanket vulnerability
certification of those installations.

A bounded registry/advisory check also returned notices for certifi, filelock,
Pillow and setuptools. Static review found no corresponding use of remote TLS,
shared filelock locks, untrusted Pillow images/PDF append, or legacy setuptools
wheel installation in the current offline app path. This is a scope assessment,
not a claim that those distributions are unaffected. No speculative upgrades
are included. The focused review is complete, with residual applicability limits
retained. Future online acquisition or expanded input functionality needs separate
assessment; use separately approved download tooling and trusted TLS, never this
runtime's affected certifi or disabled certificate validation. See the corrected
LocalASR guide linked from [installation](INSTALLATION.md).
