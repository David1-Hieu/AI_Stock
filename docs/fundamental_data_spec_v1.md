# Fundamental Data Specification v1

**Version:** `fundamental-contract-v1`

This document defines the meaning of fundamental fields used by the project.
It intentionally does **not** choose a live provider yet.

## 1. Current valuation snapshot

| Canonical field | Meaning | Unit | Required metadata |
|---|---|---|---|
| `pe_current` | Current P/E snapshot using price and EPS from the same methodology/time basis | x | `as_of_date`, `source`, `definition` |
| `pb_current` | Current P/B snapshot using price and BVPS from a consistent methodology | x | `as_of_date`, `source`, `definition` |
| `eps_ttm` | Earnings per share for trailing four reported quarters | VND/share | `as_of_date`, `source`, `definition` |
| `roe_ttm` | Trailing/provider-TTM ROE | % | `as_of_date`, `source`, `definition` |
| `roa_ttm` | Trailing/provider-TTM ROA | % | `as_of_date`, `source`, `definition` |

### Rule

An annual ratio row such as `2025-Năm` must **never** be displayed as
`P/E hiện tại`, `P/B hiện tại`, or `EPS TTM` unless the provider explicitly
states that the value is a current/trailing snapshot and the project records
its `as_of_date`, source, and definition.

## 2. Historical quarterly income

Each row must preserve the exact provider period:

```text
2026-Q2
2026-Q1
2025-Q4
2025-Q3
```

Canonical fields:

- `period`
- `revenue`
- `gross_profit`
- `net_income`
- `source`
- `definition`
- `validated`

For every provider migration, raw `period -> value` mappings must be compared
against the canonical result before `validated=True`.

## 3. Net-income definition

`net_income` is not allowed to silently change meaning between providers.
The adapter must state whether the source represents:

- total profit after tax, or
- profit after tax attributable to parent shareholders.

## 4. Provider policy

Planned migration order:

```text
Current Community/KBS
        |
        | audit only during migration
        v
vnstock_data / VCI
        |
        v
provider adapter
        |
        v
fundamental-contract-v1
        |
        +--> Analysis
        +--> Screener
        +--> Scoring
        +--> Bank pipeline
        +--> EOD
```

VCI fields remain **candidates** until raw data is checked against the same
time basis/definition and, for financial statements, against reported filings.

## 5. Migration rule

Do not change scoring thresholds while changing the fundamental provider.
Provider migration and scoring calibration must be separate phases.
