# Structured Notes Editor

After notes finish, open **Structured notes**. Every heading and passage is
editable. The fully automatic workflow still produces its initial PDFs without
stopping for review.

Click a block and choose Paragraph, Heading 1–3, Bullet list or Numbered list.
Select text for **Bold** or *Italics*. Enter splits a paragraph; Backspace at its
start joins the preceding block. Add paragraph, Remove block and Move up/down
let you reshape the complete document. Paste inserts plain text; formatting from
external documents, images, links and scripts is not imported.

Changes autosave after 700 ms of inactivity, using only the local server. **Save
now** (Ctrl+S) flushes them immediately. The save label distinguishes pending,
saving and saved changes. Navigation and shutdown flush saves first. An unsaved
tab prompts before closing. A failed save keeps the draft in that tab; it does
not report success. Another tab's conflicting revision cannot overwrite it.
For a conflict, copy any unsaved text you need and use **Reload saved version**
to reconcile. Reloading explicitly discards that tab's unsaved changes.

**Undo/Redo** (Ctrl+Z/Ctrl+Y or Ctrl+Shift+Z) includes text, formatting, insertion,
deletion and movement. It applies within the current tab/job, with up to 100
snapshots and a memory budget; it resets on reload or switching jobs. Autosave
does not erase the current tab's undo stack. Previously saved versions can be
undone in that tab and are autosaved as new revisions.

**View AI original** shows a read-only copy while preserving the editable draft.
The restore action under **More actions** explicitly replaces the draft after
saving a recoverable checkpoint. **Recover previous edits** restores that checkpoint
as a new revision; **Reload saved** reads the current saved draft. A later restore
can replace the single checkpoint, and job cleanup deletes it. Restore is also
undoable in the current tab. **Go to section** navigates headings; **Remove section**
saves the selected section's removal immediately. AI original JSON and editable
JSON are separate exports. Regenerating
AI notes or correcting the transcript is blocked while a user-edited draft exists:
export that work first, then restore the original if you intend to replace it.
PDF regeneration does not require restoring anything.

Unchanged wording retains its source links, including when you only change
formatting. Changing wording clears that passage's references. New, pasted and
split blocks do not inherit another passage's references. Original lineage is
retained separately for restoration and removed-block warnings. **User-modified —
not automatically verified** identifies text or formatting changes. AI-reconstructed
wording is also labelled as requiring semantic review, never source-span verified.
Restoring the original wording restores applicable links. Removing original blocks
displays a coverage warning. AI headings and organization always need review.

Click **Update PDF preview** to save and render only the notes PDF. It invokes
neither transcription nor local inference. The embedded preview shows the actual
saved PDF; **Open PDF in a new tab** is available if embedding is unsupported.
Direct PDF download also builds the saved revision if necessary; preview is optional.
Downloads use the same saved document revision. Any later edit hides the preview
and invalidates the old PDF until regenerated. Editing is disabled while a worker
is processing that job, preventing save/export races.

Both versions remain local in the job folder, covered by existing recovery,
optional history and cleanup after confirmed export. History stays off by default. There is no
document text in localStorage/sessionStorage, no cloud editor and no new package.
The browser/OS can still retain memory or downloaded files; cleanup is not secure
erasure. The editor accepts up to four million text characters and rejects an
oversized save explicitly rather than truncating it.

## Current verification and limitations

The standard-library suite covers provenance, source preservation, stale versions,
protection against replacing drafts, recovery, PDF-only stages and cleanup.
Historical HTTP/PDF and V8 checks are summarized in [evaluation](../EVALUATION.md).
The owner reports successful real-world functional acceptance. IME/accessibility
and every browser combination are not independently qualified. Manual editing
does not establish the quality of the original generator; semantic qualification
remains separate and incomplete.
