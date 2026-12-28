---
name: assertion-vacuity-evidence-audit
description: Audit explicit finite implication observations for assertion opportunities, passes, failures, unknowns, vacuity and inconsistent evidence claims. Use when reviewing exported property observations or verification evidence; not for evaluating SVA temporal semantics, running simulation, or establishing hardware correctness.
---

# Assertion vacuity evidence audit

Use only admitted local JSON evidence with explicit Boolean-or-null observations for each property and a stated nonvacuity requirement. Read [the schema and classification rules](references/schema.md) before constructing an input. Never infer observations from a property name, a simulator's summary, or absent samples.

Run `python3 scripts/audit.py /path/to/evidence.json` relative to the skill folder. The helper is read-only and reports deterministic JSON plus an exit status. Distinguish malformed/changing evidence, known failures, missing or uncertain evidence, and passes. A zero-sample property is not proven vacuous; unknown antecedents cannot prove vacuity. Known antecedent-false rows are not successful checks of the consequent.

Report property IDs, counts, classification, and any contradictions. If evidence is incomplete, request the missing rows or claims rather than generating them or changing requirements. Explain that the result applies only to supplied finite observations; it does not validate assertion extraction, sampling, clocking, reset, temporal semantics, coverage completeness, formal proof, or hardware.
