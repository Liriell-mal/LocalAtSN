# LocalAtSN status — 2026-12-13

**0.1.0rc3 — experimental publication candidate, not published.**

- **GO for supervised personal use.** The owner reports successful real-world
  functional acceptance, including operation with the internet disconnected.
- Architecture and features are frozen. Maintenance is limited to actual defects.
- Formal semantic qualification remains incomplete. Earlier critical semantic
  failures remain documented; functional acceptance does not erase them.
- No guaranteed semantic fidelity, production readiness, clinical validation or
  qualification for sensitive clinical use is claimed. Human review remains necessary.
- The latest owner instruction prohibits publication or pushing until an independent
  Claude Code review of the final candidate. That review is **pending**.

The candidate is prepared in a separate source-only Git repository with one root
commit, no imported development history and no remote. The original repository
and its rollback branches are preserved locally. Runtime/model/font binaries,
private data, generated exports, machine configuration, agent instructions and
raw evaluation records are excluded. Sanitized aggregate evaluation results and
original synthetic regression fixtures are included.

Application behavior is unchanged from the accepted development baseline; only
the pre-release version changes. Publication documentation and test packaging
are updated. The candidate standard-library suite passes **113/113**. No new
model, dependency, GPU benchmark or architecture work was performed.

Next step: independent Claude Code review of the exact candidate commit and its
publication inventory. Any change after review requires a new inventory and review
of the changed candidate. Do not publish private or rollback branches.
