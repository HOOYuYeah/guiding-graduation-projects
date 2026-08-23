# Quality Gates

Run gates on the exact candidate version and preserve machine-readable evidence under `qa/`. A file's presence is not proof that its gate passed.

## Stable Vocabulary

Use these gate results consistently in responses and QA reports:

| Status | Meaning |
|---|---|
| `passed` | Required checks ran against the current candidate and all acceptance criteria succeeded. |
| `blocked` | A known missing input, conflict, defect, failed test, or failed criterion prevents progression. |
| `unverified` | Evidence is absent, stale, malformed, inaccessible, environment-dependent, or the check did not complete. |

Stage records may additionally use `pending` before work starts and `in_progress` while active work or final validation is running. Do not use either activity state as a gate verdict.

Do not translate `blocked` or `unverified` into passed, complete, ready, final, or equivalent language.

## Data Gate

Require complete stage inputs, a readable and hash-matched client template, explicit client-format confirmation, no active format conflicts, source provenance and permissions, source states, and recorded student confirmations. Keep unverifiable items out of source-based output. Preserve source results in `qa/source-check.json`.

## Content Gate

Check that research questions, methods, chapters, roles, functions, data entities, screenshots, tests, results, limitations, and conclusions agree. Require every factual claim and citation to be traceable to verified evidence. Preserve the result in `qa/content-consistency.json` and reopen affected work when a mismatch changes scope.

## Engineering Gate

Run documented database initialization, application startup, and repeatable core-flow tests against the candidate system. Record commands, environment, version, outcome, failing logs, and known limitations in `qa/system-tests.json`. A failure blocks final export; preserve the evidence and provide concrete repair steps such as checking database configuration, migrations, credentials, initialization logs, services, and the failing component.

## Document Gate

Require a confirmed profile that matches the client template and candidate document. Verify structure, styles, numbering, captions, cross-references, references, privacy, and every rendered page at 100% zoom. Preserve current candidate hash and complete page inspection in `qa/word-render.json`. Incomplete or stale render QA is `unverified`, not passed.

## Current-Candidate Manifest

Before writing passed QA evidence, write `qa/candidate-manifest.json` with this exact minimal schema:

```json
{
  "schema_version": 1,
  "candidate_version": "v0.1.0",
  "artifacts": {
    "formal_document": {
      "path": "documents/论文正式版.docx",
      "sha256": "<64 lowercase hex characters>",
      "version": "v0.1.0"
    },
    "system": {
      "path": "system",
      "sha256": "<deterministic system-tree SHA-256>",
      "version": "v0.1.0"
    },
    "format_profile": {
      "path": "planning/word-format-profile.yaml",
      "sha256": "<64 lowercase hex characters>",
      "version": "<current profile_version>"
    },
    "template": {
      "path": "<current school.template path>",
      "sha256": "<64 lowercase hex characters>",
      "version": "<current source_template_version>"
    }
  }
}
```

The formal-document and system versions must equal `candidate_version`. The other versions must equal the current format-profile fields. Hash the system tree by rejecting symlinks, sorting regular files by project-relative POSIX path, and feeding each UTF-8 path, a NUL byte, its lowercase file SHA-256 in ASCII, and a line-feed byte into one SHA-256 digest. Empty directories do not affect the digest.

Every `system-tests.json`, `content-consistency.json`, `source-check.json`, and `word-render.json` report must include schema version `1`, `candidate_manifest_path: "qa/candidate-manifest.json"`, and the current manifest file's SHA-256. Any artifact edit makes the manifest stale; any manifest edit makes all earlier reports stale. Regenerate and rerun affected evidence rather than copying forward a passed status.

All schema versions are exact integers; JSON booleans are invalid. Resolve the formal document, system root, format profile, template, QA directory, every QA report, and referenced retained evidence without following symlinks at the artifact or any workspace-relative parent. Every resolved path must remain inside the project. If the current artifact set cannot be resolved and hashed, final validation reports `candidate_artifacts_unavailable` and blocks delivery.

## Substantive QA Reports

A passed `qa/system-tests.json` must add:

```json
{
  "commands": ["<executed command>"],
  "environment": {"runtime": "<observed environment>"},
  "system_version": "<current manifest system version>",
  "results": [{
    "category": "database_initialization",
    "name": "<test>",
    "executed": true,
    "status": "passed",
    "evidence_references": ["qa/evidence/<retained evidence file>"]
  }],
  "evidence_references": [{
    "path": "qa/evidence/<retained evidence file>",
    "sha256": "<64 lowercase hex characters>"
  }],
  "known_limitations": []
}
```

Commands, environment, results, and evidence references must be non-empty. Results must cover `database_initialization`, `application_startup`, and `core_workflows`; every result is executed and passed, and each required category names at least one retained evidence path. Report-level evidence entries are exact `path`/`sha256` objects whose readable contained regular files are rehashed without following symlinks. `known_limitations` is always a list, including when empty.

A passed `qa/content-consistency.json` must add named `matched` records covering `research_questions`, `methods`, `roles`, `functions`, `entities`, `screenshots`, `tests`, `results`, `limitations`, and `conclusions`; an empty `issues` list; and timezone-bearing `checked_at`.

A passed `qa/source-check.json` must add `checked_sources` records with exactly `id`, `source`, `state`, `reference`, `used_in_output`, and `sha256`. Its unique ID set exactly matches the combined project research inventory. For each ID, `reference` equals the inventory `path` when non-empty and otherwise its `reference`; state and output-use must also match. Non-verified sources must not be used in output; any used source must be verified. Local contained regular files are rehashed without following symlinks. External `http`, `https`, DOI, or `10.` references use `sha256: null`. It also requires an `unusable_sources` list and timezone-bearing `checked_at`.

## Final Delivery Validator

Run from the Skill repository root:

```bash
python3 skills/guiding-graduation-projects/scripts/validate_deliverables.py \
  <project_dir> --json-out qa/delivery-validation.json
```

Interpret exits exactly:

| Exit | Meaning | Action |
|---|---|---|
| `0` | Final delivery gate passed. | Transition delivery from `in_progress` to `passed`, assign `v1.0.0`, and only then export accepted versions. |
| `2` | Delivery is blocked. | Preserve the report; repair every missing or failed requirement; rerun all affected gates. |
| `3` | Workspace or required evidence is malformed. | Mark delivery `unverified`; repair the data structure without inventing evidence. |
| other | Invocation or environment failure. | Preserve stderr; mark delivery `unverified`; repair the validator environment. |

The validator reruns the current intake gate; requires all six final project confirmations; requires state schema version `1`, exact integer `current_stage: 7`, and exactly the seven standard stage records; requires stages 1-6 to be `passed`; and requires delivery to be `in_progress`, or `passed` for idempotent re-validation. Every stage record has exactly `status`, `confirmed_at`, and string `notes`. Passed stages require a timezone-bearing confirmation time; active delivery may use `null`. It also requires a structurally valid `documents/论文正式版.docx`, a non-empty `system/README.md`, a current candidate manifest, current-bound substantive passed system/content/source reports, and a current-bound passed all-page Word render report. `--json-out` is project-relative and cannot traverse or follow symlinks outside the workspace. A `pending` delivery stage blocks validation. After exit `0`, transition delivery to `passed`; only then export. Never edit stage state to force a validator success.
