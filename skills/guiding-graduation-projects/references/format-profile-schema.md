# Client Format Profile Schema

Create `planning/word-format-profile.yaml` separately for every client template. Write it as JSON-compatible YAML and treat it as a distilled, reviewable specification rather than a reusable school-wide shortcut.

## Required Profile Fields

Use this structure:

```json
{
  "schema_version": 1,
  "profile_version": "v0.1.0",
  "source_template_path": "sources/school-template.docx",
  "source_template_sha256": "<64 lowercase hex characters>",
  "source_template_version": "<printed version, date, or user-supplied identifier>",
  "applicable_scope": {
    "school": "<school>",
    "college": "<college or null>",
    "major": "<major>",
    "academic_year": "<year or null>"
  },
  "confirmed": false,
  "confirmed_at": null,
  "confirmed_by": null,
  "rules": {
    "page": {
      "state": "unverified",
      "reason": "The retained source is silent about page rules."
    },
    "typography": {"state": "unverified", "reason": "Source is silent."},
    "paragraphs": {"state": "unverified", "reason": "Source is silent."},
    "headings": {"state": "unverified", "reason": "Source is silent."},
    "sections": {"state": "unverified", "reason": "Source is silent."},
    "headers_footers": {"state": "unverified", "reason": "Source is silent."},
    "toc": {"state": "unverified", "reason": "Source is silent."},
    "abstracts": {"state": "unverified", "reason": "Source is silent."},
    "figures_tables_formulas": {"state": "unverified", "reason": "Source is silent."},
    "citations": {"state": "unverified", "reason": "Source is silent."},
    "references": {"state": "unverified", "reason": "Source is silent."},
    "appendices": {"state": "unverified", "reason": "Source is silent."}
  },
  "conflicts": [],
  "conflict_resolutions": []
}
```

Set `source_template_path` to the same project-relative path as `project.yaml` `school.template`. Compute `source_template_sha256` from the preserved source file. Increase `profile_version` whenever rules, sources, scope, or decisions change. Record explicit confirmation only after the user reviews the distilled rules and all conflicts.

## Exact Rule Groups

Populate every key under `rules`, even when the client source is silent and the value is explicitly `unverified`:

1. `page`
2. `typography`
3. `paragraphs`
4. `headings`
5. `sections`
6. `headers_footers`
7. `toc`
8. `abstracts`
9. `figures_tables_formulas`
10. `citations`
11. `references`
12. `appendices`

Each group must use one of these two shapes. An empty object is never a completed group:

```json
{
  "state": "verified",
  "items": [
    {
      "field": "body_text.font_size",
      "value": "12 pt",
      "source_path": "sources/school-template.docx",
      "source_sha256": "<64 lowercase hex characters>",
      "locator": "Body style",
      "applicable_scope": {"section": "body"},
      "state": "verified"
    }
  ]
}
```

```json
{
  "state": "unverified",
  "reason": "The retained source is silent about this rule group."
}
```

A `verified` group requires at least one exact item. Every item requires a non-empty field, value, source path, current `source_sha256`, page or section locator, applicable-scope object, and `verified` state. Its `source_path` must identify a readable regular file inside the project; neither the file nor any workspace-relative parent may be a symlink, and the validator recomputes the retained file hash. An `unverified` group requires a non-empty reason and may cite a missing source to identify the blocker. Do not fill silence with a generic academic default in a confirmed profile.

## Per-Client Analysis Checklist

- Inspect every template page and every section, including blank and intentionally separated pages.
- Record paper size, orientation, binding offset, margins, columns, and section breaks.
- Record font family, size, emphasis, language, spacing, indentation, alignment, and widow/orphan behavior.
- Record title hierarchy, numbering, pagination, header/footer variants, page-number format, and first-page behavior.
- Record cover, declarations, abstracts, keywords, table of contents, lists, body, acknowledgments, references, and appendices.
- Record figure, table, formula, caption, numbering, cross-reference, citation, and bibliography patterns.
- Compare the template with all school, college, major, year, supervisor, and user-supplied requirements.
- Record source path, page/section locator, effective date or version, and SHA-256 where a source is a file.
- List ambiguities, missing rules, and every conflicting value before requesting confirmation.

## Conflict Contract

Store unresolved items in `conflicts` with `id`, `field`, `sources`, `values`, and `decision_required`. Do not choose a rule by assumed recency, specificity, authority, or prior-client precedent.

Ask the user to decide after seeing the exact conflict and its sources. After an explicit decision, append a record to `conflict_resolutions` with `conflict_id`, `selected_value`, `decided_by`, `decided_at`, and `reason`; remove the item from active `conflicts`; increment `profile_version`; and request confirmation again.

Formal Word generation remains blocked while profile schema version `1`, `profile_version`, source-template path/hash/version, all four applicable-scope fields, confirmer identity, timezone-bearing confirmation time, `conflict_resolutions`, or any rule-group evidence is missing or invalid. It is also blocked while the profile path or scope differs from the current project, the template hash differs, `confirmed` is not `true`, or `conflicts` is non-empty.
