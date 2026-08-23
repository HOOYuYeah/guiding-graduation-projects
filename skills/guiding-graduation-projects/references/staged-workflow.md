# Staged Workflow

Work on one current stage at a time. Read this file, then retain only the current stage instructions and any explicitly reopened dependencies.

## Stage 1: Intake and Material Validation

- **Entry:** A client ID and workspace location are known, or a new workspace is authorized.
- **Actions:** Create or locate the workspace; inventory supplied files; populate `project.yaml`; assign source states; distill the client template; build and review the format profile; run intake validation.
- **Outputs:** `project.yaml`, `state.json`, `planning/word-format-profile.yaml`, `planning/word-format-review.md`, material inventory, gaps, conflicts, and risks.
- **Confirmation:** Obtain confirmation of identity-free project facts, topic, deadlines, source states, and the complete client format profile.
- **Exit gate:** Require the template and hash to match, every profile group to exist, conflicts to be empty, sources to be classified, and `validate_intake.py` to exit `0`.

## Stage 2: Topic and Feasibility

- **Entry:** Stage 1 is `passed`.
- **Actions:** Analyze the topic, research goals and questions, evidence availability, system scope, workload, feasibility, and risks.
- **Outputs:** Topic analysis, research scope, system boundary, feasibility assessment, and risk register.
- **Confirmation:** Obtain the student's explicit decision on title, research scope, system scope, and acknowledged risks.
- **Exit gate:** Require a coherent, evidence-supported scope that is feasible by the recorded deadlines; freeze the accepted version.

## Stage 3: Overall Solution

- **Entry:** Stage 2 is `passed` and its accepted scope is available.
- **Actions:** Plan chapters, research methods, roles, functions, business processes, entities, database, architecture, testing, and schedule; map research questions to chapters, functions, entities, and evidence.
- **Outputs:** Confirmed outline, role/function list, process model, database plan, technical architecture, schedule, and traceability map.
- **Confirmation:** Obtain explicit confirmation of the outline, requirements, database direction, architecture, and mapping.
- **Exit gate:** Require every planned conclusion and feature to have an evidence or implementation path, with unresolved decisions recorded as blockers.

## Stage 4: System Iteration

- **Entry:** Stage 3 is `passed`; requirements, database direction, and stack are confirmed.
- **Actions:** Implement the system; create database initialization, configuration examples, startup instructions, and repeatable tests; record actual results and limitations.
- **Outputs:** Frontend, backend, database scripts, configuration example, non-empty `system/README.md`, tests, and `qa/system-tests.json`.
- **Confirmation:** Obtain confirmation that requirements and observed system behavior match the student's intended project.
- **Exit gate:** Require database initialization, application startup, and core workflows to pass. On failure, save logs and failing commands in `qa/system-tests.json`, keep the stage blocked, and propose repair steps covering configuration, migrations, credentials, initialization logs, and the failing component as applicable.

## Stage 5: Formal Word Production

- **Entry:** Stages 1-4 are `passed`; the client template and format profile remain hash-matched and confirmed; required source material is verified.
- **Actions:** Use the `documents` skill and the Word delivery workflow; author only from confirmed structure, verified sources, and observed system results; render and inspect every page.
- **Outputs:** `documents/论文正式版.docx` and `qa/word-render.json`, plus revision artifacts when requested.
- **Confirmation:** Obtain explicit confirmation of document content and client-specific formatting.
- **Exit gate:** Require traceable claims, usable fields and cross-references, format-profile compliance, and passed all-page render QA.

## Stage 6: Joint Consistency

- **Entry:** Stage 5 is `passed`; candidate system, document, and design materials exist.
- **Actions:** Compare roles, functions, entities, schema, screenshots, tests, claims, results, limitations, and conclusions across all artifacts; repair mismatches in every affected artifact.
- **Outputs:** `qa/content-consistency.json`, repair list, and versioned corrected artifacts.
- **Confirmation:** Obtain confirmation of material corrections or scope changes.
- **Exit gate:** Require `qa/content-consistency.json` and `qa/source-check.json` to be `passed`; rerun system and document gates after relevant repairs.

## Stage 7: Delivery Acceptance

- **Entry:** Stages 1-6 are `passed` and candidate deliverables are complete.
- **Actions:** Transition delivery from `pending`, `blocked`, or `unverified` to `in_progress`; run final validation; review privacy, source, content, engineering, and document evidence. Permit `passed` only for idempotent re-validation.
- **Outputs:** Final package, acceptance report, delivery manifest, and defense-preparation material requested by the student.
- **Confirmation:** Obtain final student confirmation of contents, known limitations, and delivery version.
- **Exit gate:** Require `validate_deliverables.py` to exit `0` while delivery is `in_progress` or already `passed`. After success, transition delivery to `passed`, assign `v1.0.0`, and only then assemble or export the package.

## Resume Algorithm

1. Locate the intended client workspace; do not create a replacement when a workspace exists.
2. Read `project.yaml` and `state.json` before asking what to do.
3. Validate `schema_version`, `current_stage`, all seven stage records, and referenced files.
4. Reconstruct the current stage from `current_stage`, stage statuses, confirmation records, versioned artifacts, and QA evidence.
5. If records disagree or state is damaged, derive a candidate stage from the latest accepted evidence, label it `unverified`, and ask the user to confirm the reconstruction.
6. Report the recovered stage, available inputs, blockers, accepted outputs, pending decisions, and next action.
7. Continue from that stage; do not restart intake or repeat passed work unless an affected gate has reopened.

Every stage record contains exactly `status`, `confirmed_at`, and string `notes`. Record a timezone-bearing ISO 8601 `confirmed_at` for every passed stage. Delivery may use `null` only while `in_progress`; it requires a timestamp when passed.

The intake gate requires the `confirmations` object but permits it to be empty so a new project can start. Final validation requires exact, timezone-bearing records for topic/scope, overall solution, requirements/database, system status, formal Word, and final delivery. Every final confirmation record uses the exact decision vocabulary `"confirmed"`; any other value remains blocked or invalid.

## Supervisor Feedback and Reopened Gates

Save every feedback item as a new immutable file under `sources/supervisor-feedback/` with receipt time. Map its impact across topic, chapters, research evidence, roles, functions, entities, database, code, tests, screenshots, conclusions, schedule, and Word formatting.

If feedback changes a passed assumption or output, reopen that stage and every dependent gate as `blocked` or `unverified`. Update all affected artifacts and rerun their validators. Never apply a scope change only to the Word file when the design, system, tests, or evidence also change.

## Version and Preservation Rules

- Increment the patch version for small corrections that do not change a confirmed stage decision, for example `v0.2.0` to `v0.2.1`.
- Increment the minor version after a stage is confirmed, for example `v0.2.1` to `v0.3.0`.
- Assign `v1.0.0` only after the final delivery gate passes.
- Preserve original files under `sources/`, accepted historical deliverables, confirmations, QA evidence, and feedback.
- Write a new version for revisions. Never overwrite an original source or silently replace an accepted historical deliverable.
