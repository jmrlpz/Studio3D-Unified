# Participant instructions: assisted tools available

Template for a future, independently run short evaluation. Do not start until the
operator has supplied the same completed task packet and clock instructions as
for the other arms. The task packet, not this template, is the authority on the
scene or repair. No particular subject or reference is implied.

## Before the clock

Start in a new session and an empty assigned output folder on the specified
machine. You may read only the assigned task inputs and tools your packet
authorizes. You must not read other sessions, output folders, review notes or
held-back material. Do not delegate or solicit feedback. Do not invoke remote
models or unlisted services. Do not modify the original inputs or the shared
host. Stop before starting if expected input hashes or bootstrap prerequisites
are unavailable. Record any actual discrepancy rather than replacing an input.

The operator fills in the identical task issuer, brief, exact input names and
SHA-256 hashes, availability declarations, allowed host tools and assets,
protected features, renderer/device settings, locked primary and alternate
camera/frame settings, editable source format and delivery notes for each arm.
The operator takes any withheld shot or temporal check from submitted sources
later; do not reconstruct, request, or tune against it.

## Allowed work for this arm

Use the same named native authoring, rendering, file comparison and delivery
tools as the native arm, plus the operator-provisioned, pinned Studio3D
checkout and its existing project guidance. Do not install or configure
additional tools to expand the trial. Check the active Studio3D identity before
trusting a result. If relevant to the assignment, inspect the optional plan
without executing it from the provisioned checkout:

```sh
bash studio3d.sh identity --json
bash studio3d.sh adaptive --brief INPUT_BRIEF --out NEW_OUTPUT --dry-run --json
```

Use the provisioned platform's equivalent launcher if not on Linux. The tool
may route out of scope or add no useful value; proceed natively rather than
forcing an unsupported operator. If you use it, log the actual outputs or
constraints it changed, not just a tool being present or listed. The clock
policy below includes any task-specific probing done after release.

## Clock and delivery

- The operator releases the brief at T=0. Work continuously for up to **8:00**
  elapsed wall time, including task-specific setup, planning, render waits,
  manual edits, and retries. No clock pause or work outside this period.
- Protect the required source, unaffected features, renderer settings and
  paired views. Save the first useful preview as soon as it exists. Save
  reopenable milestone snapshots with elapsed times where practical; the
  blinded reviewers, not you, decide which one first qualifies as acceptable.
- At 8:00 stop and freeze the complete timed submission as it stands. Preserve
  failures or missing items as explicit statuses. Do not replace or backfill
  the timed submission. If the operator grants the common short extension,
  work for at most **2:00** more from a separate continuation copy and save a
  separate extension submission.
- Include editable source (plus authorized local dependencies), matched
  primary and alternate outputs in the requested format, requested motion
  playback or access instructions if applicable, and concise verification of
  protected requirements. Provide file paths and hashes in each snapshot.
  Keep original input bytes available and unchanged.
- In a separate ledger, use elapsed times for first useful preview, dated
  milestone snapshots, and final timed and extended delivery. Record tools
  available vs actually used, changes adopted, render/retry/manual-edit
  counts, user interventions, model capabilities declared vs verified, actual
  backend/resource measurements, and any unsupported steps. Mark what you
  did not measure as unknown; do not estimate tokens from elapsed time.

Return only your own files and ledger to the operator. Do not discuss results
with other participants, self-rank against other models, or label artistic
quality as a technical pass.
