# Machine-specific runtime authorization

The app uses only standard-library Python. ASR and PDF stages run in the separate
LocalASR runtime, preserving its inventory and reviewed-import controls. This
source release does not contain that runtime, its approval, or a portable venv.

The current dependency maintenance candidate uses PyAV 18.1.1. The baseline
approval for 18.1.0 does not cover its new DLL/PYD files or isolated copied paths.
Complete static artifact checks, obtain the explicit required signature exception,
then run normal synthetic qualification before preparing a replacement. Preserve
the previous runtime and its matching configuration/inventory/approval together
for rollback. No active runtime has yet been replaced by this correction.
The exact owner qualification grant and signature exception were recorded before
execution, and targeted normal media/transcription/integration checks pass. The
owner withdrew the additional OS filesystem-isolation requirement for these
specific tests. Neither that waiver nor the artifact grant applies automatically
to another environment. Activation and publication require separate approval.

First complete LocalASR's own runtime setup and approval. The integration expects
`runtime/independent/local.json` (including `python`), `inventory.json`, and the
LocalASR security checks. The bridge must use the exact configured interpreter.
Changing only a path does not make an unreviewed runtime safe or compatible.

After reviewing and authorizing the exact runtime for this use, create a local,
ignored `runtime-approval.json` at the LocalAtSN root with these fields:

```json
{
  "approved": false,
  "inventory_sha256": "REPLACE_WITH_SHA256_OF_LOCALASR_INVENTORY",
  "localasr": "REPLACE_WITH_ABSOLUTE_LOCALASR_PATH"
}
```

This example intentionally grants no approval. Set `approved` to true only after
the person responsible for that machine approves the exact files and any documented
provenance/signature exceptions. `localasr` must equal the native absolute path
used by the bridge, with JSON-escaped backslashes on Windows. The digest is of
the inventory file's bytes, not its parsed JSON. Calculate it locally with:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '..\LocalASR\runtime\independent\inventory.json'
```

The bridge checks this digest/path and then LocalASR verifies its inventoried
files and reviewed imports. Keep approval evidence outside the publication tree.
Do not copy the owner's private approval, invent historical provenance, or reuse
approval after changing artifacts. A hash binds bytes; it does not prove origin.
LocalAtSN does not change Windows security, install packages or grant approval.
