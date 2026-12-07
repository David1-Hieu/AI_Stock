# Financial data diagnosis — 2026-11-21

## Confirmed cause

The project FUNDAMENTAL_DATA_SOURCE is blank. The gateway therefore returns empty DataFrames without calling a financial provider. Market prices use DNSE independently. Installed Vnstock 6.0.1 reports that the DNSE financial ratio route is unsupported and identifies FHSC as a supported source.

With project .env loaded, direct FHSC calls for PVD ratio, income_statement, balance_sheet and cash_flow all returned CredentialError / VNSTOCK_CREDENTIAL_MISSING. No credentials were printed. The configured market-data access does not make these financial routes available.

## Corrections

- fundamental.py: no score or grade when all scoring inputs are missing; do not cache empty/error responses; separate successful table caches by provider.
- screening/scoring_engine.py: components with no available metrics expose score=null and available=false. If a component is missing, final_score and grade are null, eligibility is false and action is INSUFFICIENT_DATA. Actual zero observations remain valid input.
- services/analysis_service.py: explains unconfigured financial source instead of a vague missing-ratios warning.
- static/js/analysis_page.js: unavailable scoring display and partial safety assessment note.
- tests/test_missing_financial_data.py: missing-versus-zero, incomplete aggregate and cache recovery regression coverage.
- .env.example: documents optional FHSC_API_KEY without storing a key.

## Validation

50 unittest tests passed, including five new missing-financial-data tests. Sector-aware scoring regression passed for both BANK and GENERIC data. Live PVD API on port 5000 returned HTTP 200, empty financial tables, null fundamental/valuation/final scores and no grade. Technical analysis remained available.

Edge verified the actual PVD page: unavailable scores, no Grade D, no JavaScript errors. Screenshot: docs/verification/pvd-financial-unavailable.png. git diff --check passed.

## Remaining requirement

To retrieve actual financial statements through the installed FHSC adapter, configure a valid FHSC_API_KEY locally and set FUNDAMENTAL_DATA_SOURCE=fhsc, then restart the app. Do not paste keys into chat or commit .env. End-to-end financial field mapping, units and reporting periods still require verification against successful FHSC responses; this task has not claimed those responses were obtained. No synthetic financial numbers were inserted.
