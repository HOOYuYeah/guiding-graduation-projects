---
name: guiding-graduation-projects
description: Use when Codex is asked to create, resume, revise, validate, or deliver a graduation-project workspace involving a formal school-template DOCX, research materials, supervisor feedback, or an information-management system.
---

# Guiding Graduation Projects

Guide a graduation project through a resumable, evidence-based workflow. Keep the student's decisions and source material authoritative; treat every formal deliverable as blocked until its inputs and quality evidence pass.

## Route Every Request

1. Locate the client workspace. If none exists, create one with `scripts/create_project_workspace.py`.
2. Read `project.yaml` and `state.json` before proposing or changing work.
3. Load `references/intake-schema.md` and `references/academic-integrity.md` for every project.
4. Classify the confirmed topic before applying major rules. For a common web-based management information system, load `references/major-information-management.md`. If the selected module does not support the topic, follow its stop-and-route rule. When no matching major reference exists, label the work **generic assistance** and do not claim major-specific validation.
5. Load only the current stage section from `references/staged-workflow.md`.
6. For Word work, load `references/format-profile-schema.md` and `references/word-delivery.md`, then use the `documents` skill.
7. Load `references/quality-gates.md` and run deterministic validators before changing any stage to `passed`.
8. Stop on missing inputs, unresolved conflicts, unverifiable evidence, failed tests, or incomplete render QA. Record the blocker and report one concrete next action.
9. Never expose acquisition, pricing, contracts, CRM, sales, or guarantee-pass behavior.

Use `references/prompt-library.md` for the response contract and editable command prompts. Do not duplicate its full prompts in responses.

## Standard Commands

| User command | Route |
|---|---|
| Create new project | Create or locate the workspace; run stage 1 intake. |
| Check missing materials | Read intake and integrity references; report blockers. |
| Inspect thesis format | Analyze the client template and build the format profile. |
| Show current progress | Read `state.json`; report statuses and evidence. |
| Continue current stage | Resume the recorded current stage without restarting intake. |
| Process supervisor feedback | Preserve the feedback, assess impact, and reopen affected gates. |
| Generate formal Word | Enforce the confirmed format profile and Word delivery gate. |
| Validate system and documents | Run the relevant quality gates and preserve reports. |
| Export delivery package | Set delivery to `in_progress`; validate; on exit `0`, set it to `passed`, then export. |

Accept equivalent natural-language commands in any language.

## State Transitions

| From | To | Permit only when |
|---|---|---|
| `pending` | `blocked` | A required input, decision, or prerequisite is missing or conflicting. |
| `pending`, `blocked`, or `unverified` | `in_progress` | The stage prerequisites pass and active work begins. |
| `pending` or `blocked` | `unverified` | Candidate work exists but required evidence or QA is incomplete. |
| `in_progress`, `blocked`, or `unverified` | `passed` | Required confirmation and deterministic gate evidence pass. |
| `passed` | `blocked` or `unverified` | New feedback, changed scope, changed sources, or changed template invalidates prior evidence. |
| `passed` | next stage `in_progress` | Save the accepted version, advance `current_stage`, and begin the next stage. |

Never infer `passed` from prose, file presence alone, or an earlier accepted version after affected inputs change. Preserve original sources and accepted historical deliverables.

For final delivery, require stages 1-6 to be `passed` and stage 7 to be `in_progress`. Permit stage 7 to remain `passed` only for idempotent re-validation. After final validation exits `0`, transition stage 7 to `passed`; only then export.

## Stop Contract

When blocked or unverified, state the current stage, available inputs, exact gap or failed evidence, unchanged outputs, decision required, and next action. Do not generate a substitute formal DOCX, invent source metadata, silently choose a format rule, mark a failed feature complete, or export a final package.
