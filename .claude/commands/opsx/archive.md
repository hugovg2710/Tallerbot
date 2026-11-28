---
name: "OPSX: Archive"
description: Archive a completed change in the experimental workflow
category: Workflow
tags: [workflow, archive, experimental]
---

Archive a completed change in the experimental workflow.

**Input**: Optionally specify the change after `/opsx:archive`. This may be a bare change name (e.g., `/opsx:archive add-auth`) or a full/relative path to the change directory (e.g., `/opsx:archive "cloud_functions/content-ai/openspec/changes/add-auth"`). If omitted, check if it can be inferred from conversation context. If vague or ambiguous you MUST prompt for available changes.

**Resolving the change and the working directory**: The `openspec` CLI always operates on `./openspec/` of the current directory and takes a bare change **name** (it joins it to `openspec/changes/<name>`). So before running any `openspec` command, resolve the input to its owning service and `cd` there:
- If given a path, derive the service directory (the folder that contains `openspec/`) and the change name (the last path segment), then run all `openspec` commands from that service directory.
- If given a bare name, run from the current service directory (or the one evident from context); if it isn't clear which service owns it, prompt.
- Never pass a path as the CLI argument — pass the bare `<name>` and ensure the CWD is the owning service.

**Steps**

1. **If no change name provided, prompt for selection**

   Run `openspec list --json` to get available changes. Use the **AskUserQuestion tool** to let the user select.

   Show only active changes (not already archived).
   Include the schema used for each change if available.

   **IMPORTANT**: Do NOT guess or auto-select a change. Always let the user choose.

2. **Check artifact completion status**

   Run `openspec status --change "<name>" --json` to check artifact completion.

   Parse the JSON to understand:
   - `schemaName`: The workflow being used
   - `artifacts`: List of artifacts with their status (`done` or other)

   **If any artifacts are not `done`:**
   - Display warning listing incomplete artifacts
   - Prompt user for confirmation to continue
   - Proceed if user confirms

3. **Check task completion status**

   Read the tasks file (typically `tasks.md`) to check for incomplete tasks.

   Count tasks marked with `- [ ]` (incomplete) vs `- [x]` (complete).

   **If incomplete tasks found:**
   - Display warning showing count of incomplete tasks
   - Prompt user for confirmation to continue
   - Proceed if user confirms

   **If no tasks file exists:** Proceed without task-related warning.

4. **Assess delta spec sync state (informational)**

   Check for delta specs at `openspec/changes/<name>/specs/`. If none exist, note that no main-spec update will occur and proceed.

   **If delta specs exist:**
   - Compare each delta spec with its corresponding main spec at `openspec/specs/<capability>/spec.md`
   - Determine what changes will be applied (adds, modifications, removals, renames)
   - Show a combined summary so the user knows what the archive step will write

   **Do NOT run a separate manual sync here.** The archive step below (`openspec archive`) performs the delta→main-spec conversion authoritatively. This step is purely informational.

5. **Perform the archive**

   Run the OpenSpec CLI, which converts delta specs into main specs and then moves the change into `openspec/changes/archive/`. The CLI:
   - Applies each delta under `openspec/changes/<name>/specs/` onto the main spec at `openspec/specs/<capability>/spec.md` — merging into an existing spec, or creating a new one via `buildSpecSkeleton` (`# <cap> Specification` / `## Purpose` / `## Requirements`).
   - Validates the delta specs first and re-validates each rebuilt spec; on failure it prints the errors and aborts **without moving anything**.
   - Computes the dated archive name itself (`YYYY-MM-DD-<name>`) and errors if that target already exists.
   - Uses a Windows-safe move (falls back to copy+remove on `EPERM`/`EXDEV`).

   ```bash
   openspec archive <name> -y
   ```

   **Do NOT hand-roll the move with `mkdir`/`mv`** — that relocates the delta specs verbatim and never updates the main specs (the historical bug this command fixes).

   - If the CLI reports validation errors, surface them and stop (see "Output On Error"). Do NOT pass `--no-validate` unless the user explicitly accepts the spec as-is.
   - For an infra/tooling/doc-only change with no meaningful delta specs, run `openspec archive <name> -y --skip-specs` so an empty/stray delta does not abort the archive.
   - When the CLI CREATES a new capability spec, it writes `## Purpose` as a `TBD - created by archiving change <name>. Update Purpose after archive.` placeholder. **You MUST replace that placeholder as part of this archive**: read the change's `proposal.md` and the newly written `openspec/specs/<capability>/spec.md`, then edit the file so `## Purpose` contains a real 1–3 sentence description of the capability (grounded in its requirements, matching the spec's language, ≥ 50 characters). Do not leave any `TBD` Purpose behind. (Merges into an existing spec preserve its Purpose, so this only applies to newly created specs.)

6. **Display summary**

   Show archive completion summary including:
   - Change name
   - Schema that was used
   - Archive location
   - Spec sync status (synced / sync skipped / no delta specs)
   - Note about any warnings (incomplete artifacts/tasks)

**Output On Success**

```
## Archive Complete

**Change:** <change-name>
**Schema:** <schema-name>
**Archived to:** openspec/changes/archive/YYYY-MM-DD-<name>/
**Specs:** ✓ Synced to main specs

All artifacts complete. All tasks complete.
```

**Output On Success (No Delta Specs)**

```
## Archive Complete

**Change:** <change-name>
**Schema:** <schema-name>
**Archived to:** openspec/changes/archive/YYYY-MM-DD-<name>/
**Specs:** No delta specs

All artifacts complete. All tasks complete.
```

**Output On Success With Warnings**

```
## Archive Complete (with warnings)

**Change:** <change-name>
**Schema:** <schema-name>
**Archived to:** openspec/changes/archive/YYYY-MM-DD-<name>/
**Specs:** Sync skipped (user chose to skip)

**Warnings:**
- Archived with 2 incomplete artifacts
- Archived with 3 incomplete tasks
- Delta spec sync was skipped (user chose to skip)

Review the archive if this was not intentional.
```

**Output On Error (Archive Exists)**

```
## Archive Failed

**Change:** <change-name>
**Target:** openspec/changes/archive/YYYY-MM-DD-<name>/

Target archive directory already exists.

**Options:**
1. Rename the existing archive
2. Delete the existing archive if it's a duplicate
3. Wait until a different date to archive
```

**Guardrails**
- Always prompt for change selection if not provided
- Use artifact graph (openspec status --json) for completion checking
- Don't block archive on warnings - just inform and confirm
- Preserve .openspec.yaml when moving to archive (`openspec archive` moves the whole change dir)
- Show clear summary of what happened
- Archiving is performed by `openspec archive <name> -y`, which converts delta specs into main specs and validates — never hand-roll `mkdir`/`mv`, and do not run a separate `openspec-sync-specs` step (the CLI does the conversion)
- If delta specs exist, show the informational sync assessment (step 4) before archiving so the user knows what will be written
