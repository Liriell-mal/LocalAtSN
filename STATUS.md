# LocalAtSN status — 2026-12-13

**0.1.0rc3 — experimental MIT candidate; dependency correction awaits focused review.**

- **GO for supervised personal use.** The owner reports successful real-world
  functional acceptance, including operation with the internet disconnected.
- Architecture and features are frozen. Maintenance is limited to actual defects.
- Formal semantic qualification remains incomplete. Earlier critical semantic
  failures remain documented; functional acceptance does not erase them.
- No guaranteed semantic fidelity, production readiness, clinical validation or
  qualification for sensitive clinical use is claimed. Human review remains necessary.
- Independent Claude Code review of candidate `7b5506f` was **GO WITH CONDITIONS**.
  The new PyAV correction is outside that review and requires a focused review.
- PyAV 18.1.1 is prepared in an isolated LocalASR runtime. Acquisition, published
  wheel hash, RECORD and native signature checks are complete. All 72 new native
  files are unsigned; the owner explicitly accepted the exact exception before
  execution. Nine synthetic media decode cases, four LocalASR transcription/export
  cases and both LocalAtSN ASR profiles pass. The active 18.1.0 runtime is unchanged.

The reviewed candidate was prepared in a separate source-only Git repository with
one root commit, no imported development history and no remote at review. The original repository
and its rollback branches are preserved locally. Runtime/model/font binaries,
private data, generated exports, machine configuration, agent instructions and
raw evaluation records are excluded. Sanitized aggregate evaluation results and
original synthetic regression fixtures are included.

Application source behavior is unchanged from the accepted development baseline;
the pre-release version, publication documentation and test packaging are updated.
The candidate standard-library suite passes **113/113**. The external PyAV
dependency correction passes targeted native qualification. No new model, GPU
benchmark or architecture work was performed.

The owner authorizes this dependency maintenance, including locks, documentation
and normal synthetic functional tests, but prohibits publication before focused
independent review. No vulnerability reproduction or exploit testing is requested.
Active-runtime replacement and publication require separate owner approval after
focused review. Any future publication must use only the verified candidate's
main branch and mark v0.1.0rc3 as a pre-release. Never publish private or rollback branches.
