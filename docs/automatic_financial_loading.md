# Automatic background financial analysis — 2026-11-21

This supersedes the previous UI policy of waiting for the financial tab. One Analyze submit navigates to the chosen symbol, loads the existing scope=technical endpoint, renders its chart, then starts the existing full aggregate endpoint after a double requestAnimationFrame paint opportunity. No tab action is required to start financial work. Existing aggregate consumers and backend code are unchanged.

The financial pane is populated with loading status even while hidden. Opening it during a load does not start another request; opening after completion shows the already rendered results. Overview links open the pane. Full HTTP errors and successful partial responses containing financial errors offer a financial-only retry and retain the chart. Same-symbol repeated Analyze submits are blocked while price/finance is active. Different-symbol navigation remains allowed.

Browser request AbortController, disposed flag and sequence guard reject responses after pagehide. Old ACB cannot change HPG state/DOM; browser cancellation does not imply stopping work already running in Flask. No source limiter/cache/page policy changes were made.

## Live one-click results

| Symbol | Analyze -> chart visible s | Price stage FHSC | Analyze -> finance DOM ready s | Full stage FHSC | Full endpoint s | P/E | ROE % | Fundamental |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ACB | 2.099 | 1 | 102.409 | 61 | 100.287 | 7.890057 | 17.5577 | 65.0 |
| HPG | 1.81 | 1 | 57.189 | 33 | 55.365 | 13.11 | 12.62 | 77 |

Each price stage made zero financial HTTP calls. Full stage includes its existing fresh price request: ACB 61=60 financial+1 price; HPG 33=32 financial+1 price. Each user action created exactly two aggregate API calls, one scope=technical and one full; opening the financial tab after full completion created zero extra calls. Performance marks prove chart-painted <= finance-start < finance-ready while the financial tab remained hidden throughout the live fetch. Timing begins at the actual Analyze button click, not at a tab click. finance-ready is marked after financial DOM rendering.

Cache conditions: each symbol prevalidated before timing; pre-existing fundamental._FINANCE_TABLE_CACHE cleared before each symbol; new Flask g.financial_tables per API request. The current page retains the loaded bundle in memory. No new cross-request financial cache was introduced. Rate limit remains 0.6/s, complete FHSC pagination unchanged.

## Regression evidence

- 65 unittest tests passed: docs/verification/auto-finance-tests.log.
- Live actual FHSC/Edge one-click run passed for ACB/HPG: docs/verification/auto-finance-live.log and auto-finance-ui-result.json.
- 20 ACB quarter-2026-Q3 source/endpoint/UI field checks passed. Annual ratio display remains 2025: ACB P/E 7.890057, ROE 17.5577%, score 65 with partial assessment; HPG P/E 13.11, ROE 12.62%, score 77. Missing advanced bank ratios remain null with reasons.
- Controlled offline UI tests passed: auto start before tab opens, loading tab clicks deduplicate, repeated same-symbol Analyze does not reload, ACB->HPG ignores delayed ACB, financial failure keeps the chart, retries work for HTTP failure and partial-response financial errors, manual sentiment remains independent. Log: docs/verification/auto-finance-interactions.log.
- No JavaScript page errors in the live final run.

## Changed files

- static/js/analysis_page.js: automatic post-chart financial start, background progress copy, duplicate same-symbol submit guard, financial partial-error retry. Existing navigation/abort/stale protection retained.
- scripts/verify_finance_browser.py: one real Analyze click, tab stays closed until complete, DOM performance marks, exact call-count and value checks.
- scripts/verify_finance_loading_ui.py: revised automatic-start and duplicate-submit/partial-error tests.
- docs/automatic_financial_loading.md and verification artifacts.

The financial source still takes about 100 seconds for ACB. The measured change removes the second user action and starts that work as soon as the chart can be viewed; it does not claim faster FHSC pagination.

## Overview-first correction

Default tab is now Overview. Analyze always starts technical then full analysis, and Overview is updated with financial results when complete. The financial-tab handler contains no network/load/retry call at all; it only changes visible panels. Only the dedicated retry button can retry a failed financial request. UI status distinguishes in-progress from completed aggregate analysis. Price DOM performance marker is now analysis-price-rendered (the chart remains available in Technical).

Verified with 65 passing unittest tests and browser interaction regression. A separate controlled browser test replayed the previously verified real FHSC ACB/HPG payloads: financial work started with Overview visible, repeated financial-tab clicks made no extra request, the completed financial response updated Overview, and opening the tab after completion made no new request. This follow-up did not remeasure live FHSC latency.
