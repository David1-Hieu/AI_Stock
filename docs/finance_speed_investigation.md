# FHSC finance speed investigation — 2026-11-21

Outcome: no safe production speed optimization identified under the current installed API contract. Backend behavior was left unchanged. Only the diagnostic runner and verification artifacts were changed. The measured 0.112 second difference is run-to-run variation, not an optimization.

Conditions: same GET /api/analysis-data/ACB?chart_days=90 Flask route, symbol prevalidated before timing, finance global cache explicitly cleared, request-local cache initially empty. No concurrent audit runs. Keys and headers are never logged.

| Group | HTTP baseline/control | Baseline seconds | Control seconds | Delta seconds |
|---|---:|---:|---:|---:|
| ratio/year | 3/3 | 3.478 | 4.115 | +0.637 |
| income/quarter | 15/15 | 25.918 | 25.817 | -0.101 |
| balance/year | 5/5 | 7.042 | 7.286 | +0.244 |
| cash_flow/quarter | 15/15 | 24.825 | 24.903 | +0.078 |
| ratio/quarter | 7/7 | 11.266 | 11.388 | +0.122 |
| balance/quarter | 15/15 | 25.064 | 25.003 | -0.061 |
| Total endpoint | 61/61 | 101.472 | 101.360 | -0.112 |
| Actual HTTP wall time | 61/61 | 8.496 | 9.224 | +0.728 |
| Rate limiter wait | 61/61 | 89.370 | 89.721 | +0.351 |

Profile lookup: zero timed HTTP calls in both runs because symbols were prevalidated. Price: one timed HTTP call in each run; its HTTP duration is recorded separately below (not a full technical-computation stage timer). Gateway times include rate waits, network and normalization; these differ from raw HTTP-only timings. Remaining endpoint time includes technical indicators/scoring/monitor/normalization outside gateway measurements.
- Price HTTP baseline: 0.303 seconds / 1 request.
- baseline: retries=0, HTTP429=0; repeated gateway cache hits=3.
- Price HTTP control: 0.317 seconds / 1 request.
- control: retries=0, HTTP429=0; repeated gateway cache hits=3.

## Confirmed bottleneck

Income/quarter, cash_flow/quarter and balance/quarter each require 15 sequential source pages. The configured FHSC transport rate is 0.6 requests/sec (~1.667 seconds minimum spacing). Baseline rate-limiter wait is 89.370 seconds out of 101.472 (88.1%). The measured network HTTP time is only 8.496 seconds. Control reproduces this: 89.721 seconds waiting, 9.224 seconds HTTP, 101.360 total.

The installed fhsc._financials builder accepts only symbol/statement/period and supplies source page numbers. The Vnstock statement wrapper supports company_type/lang/drop_empty/format; those change normalization, not a supported history cutoff. Official documentation explicitly notes full-history pagination: https://www.vnstocks.com/docs/vnstock/v6/bao-cao-tai-chinh-fundamental . No date-range/window parameter was verified. We did not cap pages, discard periods, increase rate, parallelize around the limiter or invent undocumented params.

Existing request cache removes repeated annual ratio/income/cashflow loads. Annual versus quarterly balance are distinct requirements, not duplicate pages. All valid pagination is preserved. Cross-request caching would improve repeat loads but not this requested cold-cache comparison, and introduces freshness/invalidation semantics; it was not added without a defined policy.

## Invariants

Both measured ACB payloads matched all 20 quarter-2026-Q3 cells against previously verified source values, P/E 7.890057, ROE 17.5577%, fundamental score 65 and partial assessment. Missing bank ratios remain null with reasons. 62 unittest tests passed (finance-speed-tests.log).

## Changed file and reproducibility

scripts/verify_fhsc_finance.py now prevalidates symbols before timing, clears financial cache for each run, measures actual _RateLimiter.wait elapsed time without modifying it, records each gateway cache hit/page/attempt and raw HTTP duration. FINANCE_AUDIT_PREFIX selects output filenames. No credentials are included in reports.

From the configured project root:

    & "$env:USERPROFILE\.venv\Scripts\python.exe" .\scripts\verify_fhsc_finance.py ACB HPG

HPG endpoint regression: HTTP 200, 33 FHSC requests, 55.43 seconds, score 77, P/E 13.11, ROE 12.62%. Symbols prevalidated; financial cache cold.

## Final live browser recheck

- ACB: HTTP 200, 61 FHSC requests, 100.258 seconds; P/E 7.890057, ROE 17.5577%, score 65.0.
- HPG: HTTP 200, 33 FHSC requests, 55.128 seconds; P/E 13.11, ROE 12.62%, score 77.

Live browser ACB validated 20 displayed fields against field_evidence and source amounts; HPG matched source-derived ratios and component score. All assertions passed, with no JavaScript errors. The ACB browser run (100.258 s) is further evidence of normal 100–102 s variation, not a code-induced gain. Full log: docs/verification/finance-speed-browser.log.


## Cross-request cache terms review — 2026-11-21

Status: stopped at the user's explicit permission-scope gate. No new cache mechanism, TTL configuration, disk persistence, or live cold/warm/expired benchmark was added in this review.

Official sources checked:
- https://developers.fhsc.com.vn/rate-limits : best practices recommends caching slowly changing data endpoints and gives catalog/quotes, bank interest rates, company profiles and OHLCV history as examples; suggests 1–5 minute TTL for most UI cases.
- https://developers.fhsc.com.vn/introduction : describes API access/key responsibilities, but does not establish a BCTC storage license or retention conditions.
- https://developers.fhsc.com.vn/api-reference/phan-tich-co-ban/bao-cao-tai-chinh : documents the BCTC endpoint and request schema; no specific caching permission/retention terms were identified.
- https://fhsc.com.vn/chinh-sach-su-dung-cua-website-fhsc : sections 2 and 5 restrict copying/reuse and other uses without written agreement. Whether these website restrictions are modified by the account's Open API agreement for financial statements is not established from the public pages inspected.
- Installed vnstock-oapi FHSC terms.toml also points to the website policy and notes that additional terms are presented during API-key creation behind login. This summary is not itself a grant of rights.

This is an unresolved scope question, not a conclusion that all API caching is prohibited. The public API best-practice recommendation is positive evidence for short-term caching, but its application to financial statements/ratios and the particular account's contract remains unconfirmed. Under the user's instruction to proceed only when permission is clear, no cross-request financial cache was implemented.

Existing repository mechanisms:
- services/fundamental_data_service.py uses Flask g.financial_tables, keyed by source/symbol/table/period/language; returns copied frames and shares results only within a request. It does not provide cross-request TTL or cross-request single-flight coordination.
- fundamental.py has an existing process-global _FINANCE_TABLE_CACHE of successful nonempty standardized frames keyed by symbol/table/period/language/source. It survives requests, has no TTL or bounded eviction, and does not cover bank helpers that call the gateway directly. This pre-existing mechanism was not added or broadened in this review.
- scripts/verify_fhsc_finance.py clears that global cache before each measured symbol, so prior 61-request cold-cache timings do not demonstrate a complete cross-request cache lifecycle.

Exact confirmation needed from FHSC or the API agreement accepted by the account:
1. Does the agreement allow normalized financial-statement and period-ratio responses to be retained in server RAM and reused across requests by this local app under the same account/key?
2. Does the 1–5 minute TTL recommendation apply to these BCTC endpoints? Is there a maximum retention period or deletion requirement?
3. Is the permission limited to personal/local display, or does it also cover a Flask server serving other users? Any attribution/no-redistribution requirements?
4. Is short-term RAM retention treated differently from disk/database persistence? Proposed first phase would be RAM only, no disk.

Once clarified, the existing indefinite cache also needs to be incorporated into or bypassed by the TTL policy; adding TTL only at the gateway would leave the old standardized-frame cache stale. Tests would need to establish complete-page-only insertion, failures not cached, TTL expiry, parameter/source separation, concurrent miss deduplication, and unchanged ACB/HPG values. These tests and the requested cold/warm/expired live benchmark were intentionally not claimed as executed.


## Frontend progressive loading follow-up

See docs/progressive_finance_loading.md. Live chart visibility: ACB 2.214s, HPG 1.853s; each price stage makes 1 price HTTP request and 0 financial requests. Financial stage still takes 100.815s / 55.062s to its full response. No new cross-request cache or rate policy change. 62 unittest tests and live/offline browser checks passed.


## One-click automatic-finance follow-up

UI policy now starts full financial analysis automatically after chart paint, superseding the earlier tab-gated behavior. See docs/automatic_financial_loading.md. Live ACB: chart 2.099s, finance DOM ready 102.409s; HPG: chart 1.810s, finance DOM ready 57.189s. No source/caching policy change.
