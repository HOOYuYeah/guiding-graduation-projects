# Word Delivery

**REQUIRED SUB-SKILL:** Use `documents` for every DOCX creation, edit, render, or visual verification task.

## Template Contract

For every client template:

1. Preserve the original `.docx` at the project-relative path in `project.yaml`; never edit it in place.
2. Compute and record its SHA-256 in `planning/word-format-profile.yaml`.
3. Read the `documents` skill's `template-distill.md` and `template-create.md` completely.
4. Distill that exact retained template. Inspect and record every page and section pattern, including cover and declaration pages, blank pages, section breaks, margins, styles, headers, footers, numbering, fields, captions, references, and appendices.
5. Compare every written requirement and supervisor instruction with the template. Put unresolved differences in the active conflict list and obtain an explicit user decision.
6. Re-distill whenever the source template, requirement source, applicable year/scope, or template SHA-256 changes.

A prior-client profile, generic academic layout, or same-school template may inform the checklist but never replace this per-client workflow.

## Generation Gate

Generate `documents/论文正式版.docx` only when:

- the exact school template is present and readable;
- the client profile contains all required rule groups and its SHA-256 matches the preserved template;
- `confirmed` is `true`, `confirmed_at` is recorded, and active `conflicts` is empty;
- required structure and content are confirmed;
- every source-based claim uses verified material; and
- `validate_intake.py <project_dir>` exits `0`.

If the template is missing, name `sources/school-template.docx` or the configured `school.template` path as the blocking input and stop formal DOCX generation. Do not offer a university-neutral formal substitute.

Create from the retained template and its distilled artifact. Preserve fixed institutional content unless the user explicitly authorizes a change. Use actual Word styles, numbering, captions, fields, cross-references, sections, headers, footers, and page numbering where required.

## Render and Visual QA

Follow the `documents` skill's render-and-verify workflow after every meaningful edit batch and after any OOXML patch:

1. Render the latest DOCX to page PNGs with the packaged `render_docx.py`.
2. Confirm the render produced exactly the expected page count.
3. Inspect every page at 100% zoom; do not spot-check.
4. Check template fidelity, clipping, overlap, missing glyphs, tables, figures, captions, equations, page and section breaks, headers, footers, page numbers, fields, references, and abnormal whitespace.
5. Fix every defect, rerender the complete document, and inspect every latest page again.
6. Write `qa/word-render.json` only from the latest inspection.

Use this minimum manifest shape:

```json
{
  "schema_version": 1,
  "status": "passed",
  "candidate_manifest_path": "qa/candidate-manifest.json",
  "candidate_manifest_sha256": "<sha256>",
  "document": "documents/论文正式版.docx",
  "document_sha256": "<sha256>",
  "format_profile_sha256": "<sha256>",
  "profile_version": "<confirmed profile version>",
  "page_count": 1,
  "inspected_pages": [1],
  "zoom_percent": 100,
  "checked_at": "<ISO 8601 timestamp>",
  "issues": []
}
```

Set `status` to `passed` only when the candidate-manifest binding, document path and hash, profile hash and version, timezone-bearing `checked_at`, `zoom_percent: 100`, empty `issues`, and exact all-page sequence are current. The document, profile, QA directory, and report must resolve inside the project without a symlink at the artifact or any workspace-relative parent. Otherwise use `blocked` for known defects or `unverified` when rendering or inspection could not complete. Never deliver from stale render evidence after the document, profile, template, system candidate, or candidate manifest changes.
