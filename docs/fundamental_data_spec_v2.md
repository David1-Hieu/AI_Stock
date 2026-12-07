# Fundamental Data Contract v2

Status: Phase 6.2 preparation layer. Additive only; not yet wired into production.

Rules:
- Current metrics carry value/source/as_of_date/definition/validated.
- Legacy annual P/E, P/B, EPS never become current automatically.
- Quarterly rows require exact YYYY-Qn periods.
- Missing values stay None.
- net_income_total and net_income_parent are separate.
- Legacy ambiguous net_income stays audit-only until provider semantics are verified.
- Bank metrics remain sector-specific.
- Raw VCI mapping is deferred until Silver/vnstock_data raw output is inspected.

Phase 6.2 does not modify scoring thresholds, Recommendation v2, DB v2,
Technical520, Relative Strength, Web Screener, or current production provider routing.
