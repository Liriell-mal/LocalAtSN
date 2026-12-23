# User guide

Generated notes can be edited in **Structured notes** before final PDF export.
See [Structured Notes Editor](NOTES_EDITOR.md) for formatting, autosave, undo/redo,
original-versus-edited versions, source references and PDF preview. Manual editing
is optional and does not interrupt the automatic workflow.

If the app shows an **ASR review warning**, some original segment intervals
contain exact digital silence. Their timestamp buttons show **Review silence**;
the transcript PDF marks the same intervals and both PDFs show a warning.
Compare those passages with playback and correct them as needed. The warning
does not delete source text and cannot identify every recognition error.

## Create a job

Launch `Start LocalAtSN.cmd`, choose **New recording**, then select a local file.
WAV, MP3, M4A, MP4, MOV and MKV match LocalASR's declared formats. Decoder support
also depends on codecs inside the media. A filename extension alone does not
prove that a file is valid. Inputs are copied into a uniquely named local job;
the original is never changed. Maximum upload is 8 GiB; maximum audio duration
is five hours. Longer sources fail explicitly, rather than producing a silently
truncated transcript. At least 3 GiB beyond the upload size is reserved as a
free-space preflight, not a guarantee of total resource sufficiency.

Choose automatic language detection, English or French. ASR never translates.
Choose an already-installed notes model. **Transcript only** does not need Ollama.
Keep history unchecked unless you intend to retain the project after export.

## Three workflows

**Automatic:** LocalASR transcribes first. The app persists canonical source JSON
and generates the transcript PDF. The local model then groups the original
passages by theme and the app exports structured notes. Both documents are
unreviewed drafts until you inspect them.

**Review first:** transcription stops at review. Search or page through segments,
play a segment using its timestamp, and edit text. **Validate transcript & save
corrections** saves the entire reviewed version. Then **Generate notes** uses
exactly that version. It does not rerun ASR. Unsaved corrections are not used in
generation. The browser warns before leaving unsaved edits.

**Transcript only:** produces the full transcript and its PDF. You can edit and
validate the transcript and then **Regenerate PDFs**. No notes model runs.

## Review source and notes

The transcript shows stable segment IDs and timestamps. Pagination limits the
number of active editors; search applies to all source segments. Segment audio
stops at the segment end. Playback is optional and depends on browser codecs;
an unsupported browser media format does not invalidate server transcription.

Notes contain reconstructed thematic prose and, on partial failure, labeled
source excerpts. Click a source citation to
open the corresponding transcript segment. Large segments can be split into
source spans; their citation uses the parent segment's timestamp, not invented
subsegment timing. Multiple citations can identify consecutive exact duplicates.
Do not assume all people agreed: check whether conflicts, caveats and uncertainty
survived reconstruction.

Theme labels are model-generated, can be imperfect, and require human review.
Unassigned source passages appear in an explicit review section. A model failure
never justifies silently dropping them. If all mapping attempts fail, notes
generation fails and the transcript remains available.

## Export, retry and cancel

Open **Exports & storage** and download either PDF or canonical JSON independently.
The transcript and notes identify the source revision/hash. After any correction,
old notes/PDFs are invalidated. Export endpoints also check version sidecars to
avoid serving a stale PDF after an interrupted correction.

**Cancel processing** terminates the owned stage process. Already saved source
survives. Cancelling an Ollama request closes the client process; the separate
Ollama service may need a short time to abandon the request. **Generate notes**
can retry without retranscription. **Regenerate PDFs** uses existing documents.
If one export fails, source/notes JSON is still accessible and the app reports
an error rather than declaring all work finished.

The app permits one active job. It retains up to 30 working/history jobs;
delete finished jobs to free capacity. Interrupted jobs are marked explicitly
on restart. Progress indicates known stages/chunks, not a fabricated ETA.

## Retention and deletion

History is OFF by default. The browser uploads a working copy so a job can
resume after you close the tab. Do not remove individual files in the job
directory. A failed, cancelled or interrupted job keeps its recovery files.
Complete supervised review, retry failed stages and regenerate any missing or
stale PDFs before cleaning up.

On new imports, after verifying the saved results, LocalAtSN normally keeps
only the smaller of the upload and its full-length decoded audio for playback.
An earlier failed attempt may leave additional audio until explicit cleanup.
Older imports are never compacted automatically.

In **Exports & storage**, check that you have the original and saved downloads.

- **Preview media cleanup** shows the media size and file count for this job.
  Cancel to keep everything. Confirm to give up playback while keeping the job,
  timestamped transcript, notes, edits and PDFs. This also works for older jobs.
- **Confirm exports and remove job** (History OFF) removes the entire selected
  job, including local document versions. The preview counts only media bytes.
- **Confirm exports and keep job** (History ON) keeps documents in history.
  For new recordings, confirmation also releases playback as shown in the prompt.
  For an older job, use the separate media preview to release playback.
- **Delete job and working files** discards the selected job regardless of
  history, even if unfinished. Use it only to abandon work you no longer need.

Changing the history setting, downloading files or closing the tab never confirms
an export. Original input files and downloaded exports stay on disk.

Keep the data directory and browser download destination outside cloud-synced
folders. The browser chooses download destinations; LocalAtSN cannot enforce
your browser's settings. Local disks/backups may preserve recoverable deleted
content. Use the operating system's account/disk protections as appropriate.
