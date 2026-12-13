# Experimental publication candidate

Version: **0.1.0rc3** (proposed Git tag `v0.1.0rc3`). License: MIT for original
LocalAtSN source and original synthetic fixtures. Intended repository name:
**LocalAtSN**, public visibility, when release is authorized after review.

**Not published or pushed.** The owner's latest instruction requires independent
Claude Code review of the final publication candidate before release. This is
distinct from the completed owner functional acceptance and incomplete semantic
qualification. No remote or publication automation is configured in this candidate.

## Candidate contents

Only application source, bundled first-party web assets, launch scripts,
synthetic tests/fixture, public documentation and license notices are intended
for publication. The original development repository is preserved locally with
its rollback branches. A separate repository has one new root commit, with public
no-reply commit identity and no ancestry from the development history.

Excluded: private recordings/transcripts/notes, generated documents and screenshots,
job data, caches/temp files, credentials, personal paths, local settings/approvals,
agent/session/workspace files, raw evaluation records, model weights, proprietary
fonts, native binaries, Python environments and bundled runtimes. The original
synthetic dense regression input is expressly included as MIT test data.

No application behavior change is introduced beyond the version identifier.
Test packaging extracts pure helpers, directs results to ignored working storage
and replaces one generated-output dependency with a hand-authored compatibility
fixture. Public documentation distinguishes reported acceptance from qualification.

## Review gate

The local review handoff outside this repository identifies the exact candidate
commit/tree and every publication path with size, Git blob ID and SHA-256. Review
that committed tree and its one-commit history, the license/notice inventory,
source equivalence, test results, privacy exclusions and unresolved limitations.
Any changed candidate must have its inventory regenerated and review updated.

Do not push the development repository, any rollback/private branch, or unreviewed
history. After the required review and release authorization, publish only the
reviewed candidate branch and version. Mark the GitHub release **pre-release**;
do not describe it as clinically validated, production-ready or semantically
guaranteed. This document does not itself authorize a push.
