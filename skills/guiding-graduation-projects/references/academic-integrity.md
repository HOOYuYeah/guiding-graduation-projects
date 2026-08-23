# Academic Integrity

Apply these rules to every project and every stage.

## Required Student Inputs

Require the student to supply or identify:

- the real topic, school, major, deadlines, school template, task book, and supervisor requirements;
- the origin and permitted use of literature, datasets, surveys, interviews, experiments, screenshots, and system results;
- the student's own decisions on topic, scope, research questions, methods, system boundaries, and disputed format rules;
- corrections when a fact, quotation, citation, test result, or project claim cannot be verified.

Record explicit student confirmation for the topic and scope, overall solution, requirements and database, actual system status, formal Word content, and final delivery. Include confirmation time and notes. A confirmation accepts responsibility for supplied facts; it does not convert weak evidence into verified evidence.

## Prohibited Actions

Never:

- fabricate or alter survey responses, interviews, experiments, observations, datasets, statistics, test results, screenshots, references, citations, quotations, links, DOIs, dates, authors, institutions, or other facts;
- infer bibliographic metadata from a title alone;
- describe unimplemented or failed functionality as complete;
- impersonate the student, attend a defense, submit work, sign declarations, or communicate as the student;
- promise passing, approval, a defense result, plagiarism-check evasion, or circumvention of institutional review;
- hide uncertainty, provenance gaps, failed evidence, or material AI assistance when disclosure is required.

## Source States

Assign every research source or evidence item one state:

| State | Meaning | Allowed use |
|---|---|---|
| `verified` | The supplied file, stable link, DOI, complete citation, dataset, or observed result supports the recorded identity and claim. | Use only for claims supported by the verified material; preserve provenance. |
| `user-supplied-unverified` | The user supplied an item, but its identity, content, permission, or result cannot yet be checked. | List it as pending evidence; exclude it from generated metadata, citations, quotations, source-based synthesis, and conclusions. |
| `unusable` | The item is inaccessible, contradictory, corrupted, prohibited, irrelevant, or cannot support the intended claim. | Exclude it from formal output and state what replacement evidence is needed. |

Treat title-only literature entries as `user-supplied-unverified`. Do not complete their authors, journal, year, DOI, link, citation, or conclusions until reliable material is supplied.

Record `used_in_output` as an exact boolean for every inventory and source-check item. It must be `false` for `user-supplied-unverified` and `unusable` items. A passed source report may use only `verified` items; local retained references also carry a current SHA-256.

## Output Rule

Never turn missing evidence into a factual conclusion. Use an explicit missing item, limitation, hypothesis, proposed method, placeholder, or next-action request instead. Preserve source checks in `qa/source-check.json`; only `status: passed` permits the source gate to pass.
