# Prompt Library

Use these editable response prompts for the nine standard commands. Replace bracketed values with workspace evidence; do not invent missing values.

Every response must display these six slots in this order:

```text
Current stage: [project ID, stage number/name, status]
Inputs: [available and newly supplied inputs]
Gaps: [missing, conflicting, failed, or unverifiable items]
Outputs: [existing and proposed files; say unchanged when stopped]
Decisions: [confirmed choices and confirmation required]
Next action: [one concrete user or agent action]
```

## Create New Project

```text
Current stage: [client ID or pending ID] · Stage 1 Intake · [status]
Inputs: [workspace root, supplied identity-free project facts and files]
Gaps: [required intake fields and files not supplied]
Outputs: [workspace path, project.yaml, state.json]
Decisions: Confirm the client ID, major, school, topic, deadlines, and supplied-source ownership.
Next action: [create the workspace or request the single next blocking input]
```

## Check Missing Materials

```text
Current stage: [project ID] · Stage [number/name] · [status]
Inputs: [files and fields found in project.yaml and sources/]
Gaps: [missing items, source states, conflicts, stale evidence]
Outputs: [material inventory and QA report path, or unchanged]
Decisions: Confirm corrections to the inventory and ownership/permission statements.
Next action: Supply or correct [highest-priority blocker].
```

## Inspect Thesis Format

```text
Current stage: [project ID] · Stage 1 Intake · [status]
Inputs: [template path/hash and every requirement source]
Gaps: [missing template, unreadable pages, silent rule groups, conflicts]
Outputs: [word-format-profile.yaml and word-format-review.md, or unchanged]
Decisions: Choose explicitly between [conflicting values] and confirm the complete client profile.
Next action: [supply the exact template / resolve conflict / confirm profile]
```

## Show Current Progress

```text
Current stage: [project ID] · Stage [state.json current_stage/name] · [status]
Inputs: [accepted versions, confirmations, and current QA evidence]
Gaps: [blocked, pending, unverified, or inconsistent state]
Outputs: [passed outputs and current candidate outputs]
Decisions: [none or the decision required to continue]
Next action: [resume current stage or repair state/evidence]
```

## Confirm a Stage Decision

Use this prompt whenever a stage, scope, format conflict, or deliverable needs explicit student confirmation. It supports the standard commands rather than adding a separate command.

```text
Current stage: [project ID] · Stage [number/name] · [status]
Inputs: [exact candidate version, evidence, and decision options reviewed]
Gaps: [unresolved facts or none; confirmation never cures unverifiable evidence]
Outputs: [artifact and confirmation record to freeze after acceptance]
Decisions: Confirm, reject, or revise [specific decision]; record actor, time, and notes.
Next action: [record the decision and run the exit gate / revise the named item]
```

## Continue Current Stage

```text
Current stage: [reconstructed project ID and stage] · [status]
Inputs: [project.yaml, state.json, current-stage sources and accepted outputs]
Gaps: [current blockers or unverified reconstruction]
Outputs: [current-stage outputs to create or modify]
Decisions: [confirmation required before the exit gate]
Next action: Continue [specific current-stage action]; do not restart intake.
```

## Process Supervisor Feedback

```text
Current stage: [project ID] · Stage [number/name] · [status after impact review]
Inputs: [immutable feedback file, receipt time, affected accepted versions]
Gaps: [ambiguities and affected evidence not yet rerun]
Outputs: [impact map, change plan, reopened stage records, versioned revisions]
Decisions: Confirm scope changes and the gates to reopen.
Next action: Update [first affected artifact] and rerun [first affected gate].
```

## Generate Formal Word

```text
Current stage: [project ID] · Stage 5 Word · [status]
Inputs: [template path/hash, confirmed profile version, verified sources, actual system results]
Gaps: [missing template/profile confirmation/conflict/source/system/render prerequisite]
Outputs: [documents/论文正式版.docx and qa/word-render.json, or unchanged]
Decisions: Confirm content and the client-specific format profile.
Next action: [resolve the named blocker or create/render/inspect the candidate]
```

## Validate System and Documents

```text
Current stage: [project ID] · Stage [number/name] · [status]
Inputs: [candidate hashes/versions and current data, content, engineering, document evidence]
Gaps: [failed, missing, malformed, stale, or unverified checks]
Outputs: [qa/system-tests.json, source-check.json, content-consistency.json, word-render.json]
Decisions: Confirm any repair that changes scope or accepted content.
Next action: Repair [first failing check] and rerun every affected gate.
```

## Export Delivery Package

```text
Current stage: [project ID] · Stage 7 Delivery · [status]
Inputs: [accepted candidates, stages 1-6 passed, delivery in_progress or passed, final validation evidence]
Gaps: [validator errors, privacy issues, missing confirmation, or none]
Outputs: [delivery package and manifest only after exit 0; otherwise unchanged]
Decisions: Confirm final contents, known limitations, and delivery version.
Next action: [repair the named blocker / confirm, validate, set delivery passed, then export v1.0.0]
```

When stopped, make `Outputs` explicitly say that formal or final outputs remain unchanged. Keep the `Next action` concrete: name a path, decision, command, evidence item, or repair target.
