# Machine-specific runtime authorization

The app uses only standard-library Python. ASR and PDF stages run in the separate
LocalASR runtime, preserving its inventory and reviewed-import controls. This
source release does not contain that runtime, its approval, or a portable venv.

The [RC3 release](RELEASE.md) uses PyAV 18.1.1 in the separate LocalASR runtime.
An approval for 18.1.0 does not cover the new DLL/PYD files or a different path.
The maintainer approved the exact [unsigned files](DEPENDENCIES.md#pyav-correction),
tested the updated runtime and activated it on the original machine. Those
exceptions and the test-specific choice of OS isolation do not transfer.

On a new installation or upgrade, complete static checks and obtain any required
signature exceptions before loading the native files. Use synthetic media to
test a new runtime separately before activating it for everyday use. For rollback,
keep the previous runtime, configuration, inventory and matching approval together.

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
