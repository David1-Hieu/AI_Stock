# Progressive price / finance loading — 2026-11-21

## Outcome

The page now opens the technical pane directly. The existing scope=technical aggregate API returns prices/indicators first. Full financial analysis starts only on explicit financial-tab intent; the overview button opens that tab. The full endpoint contract is unchanged for other callers. No new financial cache was added.

Financial loading/errors/retry are rendered inside the financial pane. Existing charts remain usable while finance loads or fails. Repeated financial-tab clicks share the active request. A completed full bundle is reused in page memory. On pagehide an AbortController cancels the browser fetch and a disposed/request-sequence check rejects late responses. ACB -> HPG still uses full page navigation, which also isolates the old DOM. Browser cancellation does not guarantee cancellation of work already running in Flask; no claim of server-side job cancellation is made.

If the financial tab is clicked while prices are still loading, the intent is remembered and finance starts after the price response. Initial price fetch does not trigger financial work by itself.

## Measured live browser results

| Symbol | Selection to visible chart (s) | Price-stage FHSC requests | Price-stage financial requests | Financial-tab to full response (s) | Full-stage FHSC requests | P/E | ROE % | Fundamental |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ACB | 2.214 | 1 | 0 | 100.815 | 61 | 7.890057 | 17.5577 | 65.0 |
| HPG | 1.853 | 1 | 0 | 55.062 | 33 | 13.11 | 12.62 | 77 |

Chart timing begins at browser navigation to the selected symbol and ends when the actual SVG chart becomes visible. Financial timing begins with tab click and ends when the full network response is available; rendering was then separately awaited and all displayed values asserted after a 300ms settling interval. These are not claimed to be a precise DOM-completion performance mark for finance. Financial request counts include its existing fresh price fetch (1), so ACB 61=60 financial+1 price and HPG 33=32 financial+1 price. Price-only requests were asserted to make zero financial HTTP calls.

The prior 101.47-second cold-cache number is the full financial endpoint, not a historical selection-to-visible-chart measurement. The earlier frontend already used scope=technical but defaulted to Overview and used a shared loading status. There is no apples-to-apples historical chart-visibility timing, so no numeric chart speedup relative to that 101.47-second endpoint is asserted. The measured result demonstrates visible charts independently of the financial wait.

## Cache and rate conditions

Before each symbol, the runner clears the pre-existing process-global fundamental._FINANCE_TABLE_CACHE. Symbol validation is prewarmed consistently with preceding benchmarks. Each Flask request starts with a fresh g.financial_tables cache; repeated table loads within it still share data. Technical data is retained in latestBundle on the page. No cross-request BCTC TTL cache, persistent cache, or price cache was added. API rate policy 0.6/s and complete pagination remain unchanged. Existing server cache semantics match prior cold-cache runs; the page no longer hides the chart behind the initial Overview tab.

## Verification

- 62 unittest tests pass; old success-message contract updated to separate price/finance states.
- Live ACB/HPG browser requests use actual FHSC. P/E/ROE/component score match endpoint formatting. ACB 20 quarter-2026-Q3 fields match source evidence and preserve signs/units.
- ACB score 65 remains partial; HPG score remains 77. NIM/CIR/LDR and bank growth remain null with reasons.
- Live repeated-tab test observes exactly one full aggregate API request per symbol; switching back to Technical while finance loads keeps the chart visible.
- Separate offline interaction test controls delayed/error responses: no finance request before tab intent, repeated clicks deduplicate, late ACB cannot overwrite HPG, and finance errors/retry leave the price chart intact. These fixtures are not used as proof of live FHSC success.
- Live final run has no JavaScript page errors.

## Files

- static/js/analysis_page.js: default visible chart, independent loading/error/retry, intent gating, AbortController/stale guards and deduplication.
- scripts/verify_finance_browser.py: separate stage timing/HTTP counts and cold-cache setup; live field checks.
- scripts/verify_finance_loading_ui.py: controlled race/error/deduplication browser tests.
- tests/test_analysis_entry_ux_v1.py: revised success-state contract.
- docs/verification/progressive-finance-live.log, progressive-finance-ui-tests.log, progressive-finance-unittests.log and latest screenshots/payloads: evidence.

The backend aggregate route and existing non-UI consumers were not changed. Financial computation time remains approximately 100 seconds for ACB; this change improves when prices become viewable and how financial progress/failure is communicated.
