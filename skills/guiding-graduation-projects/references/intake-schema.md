# Intake Schema

Use `project.yaml` as the editable project configuration and `state.json` as workflow state. Write both as indented JSON objects: JSON is valid YAML 1.2 and is parseable by the standard-library `json` module. Do not use YAML-only syntax.

## `project.yaml` Groups

Keep these exact top-level groups from the workspace creator:

| Group | Fields |
|---|---|
| `schema_version` | Integer schema version; use `1`. |
| `client` | `id`, `major`, `school` |
| `timeline` | `deadlines` object keyed by milestone name |
| `school` | `template`, `requirements` |
| `topic` | `title`, `background`, `objectives`, `questions` |
| `research` | `materials`, `data_sources` |
| `system` | `requested_stack`, `default_stack` |
| `generation` | `language`, `track_changes` |
| `confirmations` | Named confirmation records with time, actor, decision, and notes |

Do not rename, omit, or add top-level groups. `schema_version` is the exact JSON integer `1`; booleans are invalid. The validator also enforces the documented field shape and types inside every group.

Each `research.materials` and `research.data_sources` entry has exactly `id`, `path`, `reference`, `state`, and boolean `used_in_output`. IDs are globally unique across both lists. At least one of `path` or `reference` is non-empty, and the combined inventory must contain at least one item. `state` is exactly `verified`, `user-supplied-unverified`, or `unusable`; every non-verified item has `used_in_output: false`.

`confirmations` must exist as an object during intake, but it may be empty while later stages have not occurred. Final delivery separately requires `topic_scope`, `overall_solution`, `requirements_database`, `system_status`, `formal_word`, and `final_delivery`. Each final record has exactly string `actor`, exact `decision: "confirmed"`, timezone-bearing `confirmed_at`, and string `notes`. Rejected, declined, pending, approved, or any other decision value does not satisfy the final gate.

## Required Fields by Stage

| Stage | Required configuration or evidence before exit |
|---|---|
| 1 Intake | Non-empty `client.id`, `client.major`, `client.school`, at least one non-empty `timeline.deadlines` entry, non-empty `school.template`, non-empty `topic.title`, readable template, confirmed format profile, and source-state inventory. |
| 2 Topic | Confirmed title, background, objectives, questions, research scope, system scope, feasibility, and risks. |
| 3 Solution | Confirmed chapter plan, role/function list, process model, data-entity plan, technology decision, schedule, and cross-output mapping. |
| 4 System | Confirmed requirements and database design, chosen stack and environment, runnable source, initialization instructions, and reproducible system-test evidence. |
| 5 Word | Confirmed client format profile, verified research materials, confirmed structure, and actual system results used by the document. |
| 6 Consistency | Candidate system, formal Word document, design materials, source check, and system-test report. |
| 7 Delivery | Stages 1-6 `passed`, delivery `in_progress` (or `passed` for re-validation), and every artifact required by the delivery validator. |

Do not treat later-stage fields as optional merely because the initial scaffold leaves them empty.

## File Placement

- Preserve uploaded originals under `sources/`; never overwrite them.
- Put the school template at the path named by `school.template`, normally `sources/school-template.docx`.
- Put format notices under `sources/format-requirements/`, task books under `sources/task-book/`, supervisor feedback under `sources/supervisor-feedback/`, literature under `sources/literature/`, research data under `sources/research-data/`, and supporting references under `sources/references/`.
- Put plans and the client format profile under `planning/`, implementation under `system/`, candidate documents under `documents/`, superseded or review versions under `revisions/`, machine-readable evidence under `qa/`, and only passed final artifacts under `delivery/`.
- Create a new versioned output instead of silently replacing an accepted artifact.

## Sensitive Data

Keep personally identifying, confidential, credential, consent, and participant data only in the client workspace locations required for the project. Do not copy sensitive values into Skill references, test fixtures, generic logs, prompts, screenshots, or reusable examples. Redact delivery materials where the project does not require disclosure. Never commit secrets or live credentials.

## Intake Validation

Run from the Skill repository root:

```bash
python3 skills/guiding-graduation-projects/scripts/validate_intake.py \
  <project_dir> --json-out qa/intake-validation.json
```

Interpret exits exactly:

| Exit | Meaning | Action |
|---|---|---|
| `0` | Intake is valid. | Preserve the report and evaluate the stage confirmation. |
| `2` | Intake is blocked. | Keep formal Word generation stopped and resolve every reported error. |
| `3` | Workspace or output path is malformed or unsafe. | Repair the path structure; do not write outside the workspace. |
| other | Invocation or environment failure. | Preserve stderr, mark the gate `unverified`, and repair the validator environment. |

This validator checks the core intake and Word-format prerequisites. The retained template must be a clean ZIP package whose CRC check passes and which contains `[Content_Types].xml` and `word/document.xml`. Project, state, template, profile, and verified-rule source paths must stay inside the project and must not contain a symlink at the artifact or any workspace-relative parent. `--json-out` is project-relative, rejects absolute or parent-traversal paths, and uses an atomic no-symlink write. Intake does not require future-stage confirmations; the final validator does.
