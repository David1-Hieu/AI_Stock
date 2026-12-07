# FHSC financial endpoint validation — 2026-11-21

Endpoint: GET /api/analysis-data/{symbol}?chart_days=90 (the same URL called by the financial-load button, without scope=technical). Audit runs invoke the real Flask route with test_client; browser validation serves the same Flask app and uses actual HTTP/Edge. Neither test substitutes financial responses.

## Corrections

Gateway uses Flask g cache keyed by source, symbol, table, period and language. Cache lifetime is one request and returned frames are copies. Annual and quarterly requests remain distinct. Statements request format=wide and lang=vi; ratios retain the provider's period-row format. The bank ratio parser sorts year/quarter descending.

ACB latest quarterly ratio row 2026-Q3 has null pe/eps/roe/roa. The UI now explicitly displays annual 2025 source ratios and explains the period choice; no synthetic quarterly value is calculated. Vnstock 6 ratio ROE/ROA/net_margin values are percentage points, so they bypass the legacy magnitude-based percentage heuristic. Annual ACB ROE input=17.5577 percent, output=17.5577 percent, rendered 17.6%. HPG input=12.6206 percent, output=12.62 percent after rounding, rendered 12.6%. No second multiplication/division by 100 is performed.

P/E is source-computed, not recalculated from the current market close. ACB annual 2025 P/E=7.890057 and EPS=3041.803301 VND/share; HPG annual 2025 P/E=13.112665 and EPS=2013.320663 VND/share. The technical close belongs to 2026-11-20 (ACB 19.60 thousand VND); it must not be represented as the numerator of the historical source P/E. FHSC ratio rows do not expose their exact price date or ROE profit/equity averaging inputs. This validation compares source-provided ratios directly; it does not claim an independent recomputation of provider formulas.

## ACB measured result

HTTP 200, 62 actual FHSC HTTP requests, 102.497 seconds. No repeated request identity or retry was observed (all attempt=1). Calls include profile/price and financial tables.

Gateway loads:
- ratio/year: 3 HTTP, 4.224 seconds.
- income/quarter: 15 HTTP, 26.066 seconds; bank re-call is cache hit, 0 HTTP.
- balance/year: 5 HTTP, 7.044 seconds.
- cash_flow/quarter: 15 HTTP, 24.871 seconds; bank re-call is cache hit, 0 HTTP.
- ratio/quarter: 7 HTTP, 11.891 seconds.
- ratio/year annual display fallback: cache hit, 0 HTTP.
- balance/quarter: 15 HTTP, 24.781 seconds. This differs from annual balance and is a legitimate load.

Earlier baseline tracing demonstrated sequential income pages 1–14, not a looping cursor. The earlier full pre-fix trace was not retained as an artifact; do not infer a complete pre/post speedup or exact pre-fix request total from it. The prior user-session full-analysis request was cancelled without a recorded elapsed duration, so there is no defensible timeout duration to report for that attempt.

## Scoring

ACB BANK bank-v1.1 fundamental score=65. ROE 17.5577 scores 65 with configured weight .15; ROA 1.6535 scores 65 with configured weight .10. The existing scorer normalizes available weights to .6/.4, giving 65. NIM/CIR/LDR/NII growth/credit growth/deposit growth/profit growth remain missing and contribute no fabricated zero; their warnings are shown. This is a partial score under existing rules, not a complete assessment. Config: config/scoring_config.json.

HPG browser result: fundamental component score=77; full detailed breakdown is stored in the endpoint audit JSON. The UI now uses the same component score as the endpoint for regular companies as well as banks, instead of mixing the separate legacy score.

## Browser and tests

Edge clicked the financial-load button for ACB and HPG, waited for final HTTP 200 payloads, and compared P/E, ROE and fundamental component score using the UI's Vietnamese number rounding. Both passed, with no page JavaScript errors. Evidence: finance-ui-result.json, finance-browser.log, finance-ui-ACB.png, finance-ui-HPG.png under docs/verification.

58 unittest tests passed, including request cache reuse/isolation and annual-period/percentage tests. Updated existing wide-call and score-contract tests for the corrected behavior.

## Source failures and remaining missing data

One separate HPG endpoint attempt returned financial HTTP 429 for ratio/year, income/quarter, balance/year and cash_flow/quarter (6 FHSC requests total, 8.794 seconds including successful profile/price). This did not count as successful financial retrieval. A later browser attempt returned real ratios and score successfully. Gateway errors now expose table/period/type in the payload, including rate limiting.

Bank statement helpers still use legacy item_id identifiers while FHSC wide uses VAS id values (for example IS_NET_INTEREST_INCOME). Therefore bank detailed income/balance/cashflow fields may remain missing; do not claim that those detailed tables are fully mapped. The ratio and score checks above are independently validated. The missing advanced bank ratios are not returned as columns in the 40-column ratio contract; no new formula was invented to fill them.

## Final HPG endpoint measurement

HPG final isolated run: HTTP 200, 34 FHSC HTTP requests, 55.711 seconds. Annual ratio period 2025: P/E 13.11, ROE 12.62 percent. Fundamental 77 = ROE 11 + ROA 8 + revenue growth 20 + profit growth 20 + net margin 8 + EPS 10. Input growth values: revenue YoY 70.88%, profit YoY 106.01%; these come from the current income parser, while ratio inputs are annual 2025. Mixed-period inputs should not be described as one single BCTC period. Full payload and HTTP trace are in docs/verification/fhsc-finance-HPG.json.
