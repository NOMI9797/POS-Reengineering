# POS Reengineering: Documentation Index

| File | Phase / content | Owner |
|---|---|---|
| [01-inventory-analysis.md](01-inventory-analysis.md) | Phase 1: asset inventory, classification, dependency maps | Member A |
| [02-legacy-system-documentation.md](02-legacy-system-documentation.md) | Phase 2: restructured legacy documentation (overview, architecture, class/sequence diagrams, data dictionary, business rules BR-01…18, dependencies and limitations) | Member A |
| [03-risk-register.md](03-risk-register.md) | Risk register (maintained throughout) | Member A (all contribute) |
| [04-refactorings-member-A.md](04-refactorings-member-A.md) | Member A's 3 refactorings (A1–A3) with before/after code | Member A |
| [05-team-handoff.md](05-team-handoff.md) | Smells, confirmed defects, data smells, proposed refactorings for B and C, how to run legacy | Member A → B, C |
| [06-reverse-engineering.md](06-reverse-engineering.md) | Phase 3: metrics per class, recovered algorithms, recovered data model, code smell catalogue S-01…14, data smell catalogue DS-1…12, defect confirmation | Member B |
| [07-data-restructuring.md](07-data-restructuring.md) | Phase 5: new schema and ER diagram, normalisation, migration design, inconsistencies resolved, validation report | Member B |
| [08-refactorings-member-B.md](08-refactorings-member-B.md) | Member B's 3 refactorings (B1–B3) with before/after code, deviations D-B1…5 | Member B |
| [09-forward-engineering-member-C.md](09-forward-engineering-member-C.md) | Phase 6: technology and layered architecture, feature routes, legacy/new comparison, class-to-file mapping, refactorings C1–C3, test result, application screenshots | Member C |
| [10-refactorings-member-C.md](10-refactorings-member-C.md) | Member C's 3 refactorings (C1–C3) with before/after code and tests | Member C |
| [Member-C-Report.md](Member-C-Report.md) | Member C report section (summary of Phase 6) | Member C |
| [Member-C-Slides.md](Member-C-Slides.md) | Member C slide outline | Member C |
| [member-b-live-demo.md](member-b-live-demo.md) | How to run Phase 3 and Phase 5 live, what to explain, screenshot checklist | Member B |
| [Team-Work-Guide.md](Team-Work-Guide.md) | **Start here:** short guide to who does what (A done, B and C to do) | Member A → all |
| [Team-Work-Guide-detailed.md](Team-Work-Guide-detailed.md) | Detailed reference for B and C: schema, test values, patterns | Member A → B, C |
| [Member-A-Report.md](Member-A-Report.md) | Member A report (source of the Word file) with diagrams and screenshots | Member A |
| [inventory-live-demo.md](inventory-live-demo.md) | How to run the inventory analysis live (SonarQube + terminal) | Member A |
| `screenshots/` | Tool evidence: `member-a/` (terminal steps 1–8), `member-a-sonar/` (SonarQube views) | Member A |
| `../analysis/inventory/` | Inventory script (`inventory.sh`) and its saved output | Member A |
| `screenshots/member-b-sonar/`, `member-b-db/`, `member-b/` | Tool evidence for Phases 3 and 5: SonarQube views, migrated tables, terminal steps | Member B |
| `screenshots/member-c/` | Application pages of the reengineered system (login, checkout, receipt, forms, low stock, reports) | Member C |
| `../analysis/forward-engineering/` | Saved output of `manage.py check` and `manage.py test` (189 tests) | Member C |
| `../analysis/reverse-engineering/` | Phase 3 script (`reverse-engineering.sh`, sections 1–6) and its saved output | Member B |
| `../analysis/data-migration/` | Phase 5 script (`run-migration.sh`, sections 1–6), ER diagram generator and saved output | Member B |
| `../analysis/sonarqube/` | SonarQube scripts: `setup-sonarqube.sh` (once per laptop), `start-`, `run-sonar-scan`, `stop-` | Member A, used by B |
| `../analysis/legacy-bug-probe/` | Executable evidence for defects P1–P8 (`run-probe.sh`, `probe-output.txt`) | Member A |
| `../legacy-pos/` | Unmodified clone of the legacy system (`yangzai/unit1-ca` @ `87bee5f`) | reference |

Diagrams are written in Mermaid. They render on GitHub/GitLab, in VS Code (Markdown Preview Mermaid extension) and at mermaid.live, where they can be exported as PNG/SVG for the Word report.
