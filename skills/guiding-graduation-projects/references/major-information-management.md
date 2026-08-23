# Information Management Major

Apply this module only to common web-based management information system topics. Consume the confirmed topic and scope, available research inputs, client requirements, and the current section of the staged workflow before making a major-specific assessment.

## Eligibility and Research

Require both:

- literature review or competitor analysis; and
- real interviews, a real survey, or credible existing data that can support requirements.

Keep the evidence rules in `academic-integrity.md`: do not invent participants, responses, data, findings, or source details. If the topic is not a common web-based management information system, stop major-specific assessment, explain why this module does not apply, and route to the matching major module or generic assistance.

## Default Scope Review

Use these defaults to trigger review:

| Dimension | Default review trigger |
|---|---|
| Role model | About 3 meaningful roles |
| User-side scope | At least 8 meaningful level-one functions |
| Management-side scope | At least 5 meaningful level-one functions |
| Database scope | At least 12 meaningful business tables |

These thresholds are review triggers, never quotas or automatic pass/fail gates. Confirmed school and supervisor rules override them. When a design falls below a trigger, assess whether the confirmed topic, real workflows, evidence, and schedule justify the smaller scope. Do not add empty roles, duplicate functions, lookup-only tables, or other meaningless design elements merely to reach a number. Passing a threshold does not prove that the scope is coherent.

## Required Design Outputs

Require the applicable stage outputs plus:

- use cases;
- business flows;
- an ER diagram;
- a relational schema;
- an interface prototype or running UI; and
- test evidence from the implemented system.

Use `Vue 3 + Spring Boot + MySQL` as the default stack only when the client has not specified a stack. Record and follow a confirmed client stack instead of replacing it with the default.

## Consistency Check

Maintain this matrix for every material scope item:

```text
research question -> requirement -> function -> table/entity -> implementation
-> test -> thesis section -> actual screenshot
```

Flag every broken, unsupported, or contradictory link. A function without research or requirement support, a table without a business purpose, an implementation claim without a passing test, or a thesis claim without an actual screenshot remains blocked or unverified under the staged workflow.
