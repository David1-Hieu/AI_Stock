# AI STOCK — refinement and validation (2026-11-20)

## Scope and runtime
Existing Flask/Jinja application, shared CSS, vanilla JavaScript. Entry point: app.py; feature routes: routes/features.py; data bundle: services/analysis_service.py. No database migration, financial formula, model configuration, or package upgrade was made.

## Reproduced defects
- Browser: submit ACB at /analysis -> /analysis/ACB (200) -> GET /api/analysis-data/ACB?chart_days=90 (503). Error reason REFERENCE_UNAVAILABLE; original message: `Vnstock Reference.equity.list() không có cột mã cổ phiếu.` No browser pageerror at failure.
- Underlying KBS host kbbuddywts.kbsec.com.vn timed out on /iis-server/investment/stock/search/data. Validation stopped the pipeline before analysis.
- VCI Listing successfully returned 1,757 listed-symbol rows including ACB. Validation now falls back to this actual listing, never a fabricated ticker universe. Both unavailable still returns REFERENCE_UNAVAILABLE.
- Network failures were retried for every compatibility argument variation in the fundamental adapter. The adapter now advances to the next configured provider for transport/rate-limit failures; argument TypeError retries remain.
- VCI ratio response for ACB contained 16 columns all labelled 2018, with shape (54, 19). It caused `Cannot set a DataFrame with multiple columns to the single column __sort_key`. Duplicate columns are rejected before normalization, rather than guessing periods. Missing ratios are surfaced through the existing errors.fundamental field. Other available data remains visible.
- Installed versions observed: vnstock 4.0.7, vnstock_data 0.0.1, pandas 2.3.3. The installed vnstock_data package reports itself as a nonfunctional placeholder; the existing community fallback remains in use.

## UI corrections
- Shared dashboard grid aligns cards at their natural height; empty chart state does not reserve a large chart area.
- Signal cards use 16px vertical/18px horizontal padding, 12px gaps, wrapping ticker/badge headers and 1.6 line height.
- Header height and anchor scroll offsets share a token; opaque sticky header; page bottom clearance for the floating assistant.
- One floating assistant entry point; redundant header button removed. Panel remains within the viewport with independently scrolling messages.
- Screener chips wrap with consistent spacing, controls have consistent heights, numeric columns align right and row hover/focus states remain visible. Existing 15-symbol maximum, scoring, filtering and sorting are unchanged.
- Dashboard and Screener identify saved calculations with their calculation time. Trading-session dates remain separate. EOD refresh updates monitor/watchlist/benchmark data; running Screener refreshes screening results. Old dates are not overwritten.

## Verification
- unittest discovery before AI fixes: 16 tests passed, including provider fallback, transport fallback, compatibility retry and duplicate-period rejection.
- Standalone test files: 47 passed. Nine initially needed repository PYTHONPATH; all nine passed on rerun with that environment correction.
- Playwright/Edge: seven major routes at 1920x1080, 1440x900, 1366x768, 1024x768, 768x1024, 390x844. Top/scrolled header checks and document overflow checks. Temporary SQLite isolates CRUD checks from user holdings/watchlist.
- Browser fixtures are used only for deterministic Screener controls and AI rendering/security tests. They are not shipped as market data. Live-provider checks are reported separately below.
- No claim that every possible text/control overlap has been automatically proven. Before screenshot was captured during reproduced failure, not supplied by the user; five referenced screenshots were not present among accessible attachments.

## Modified files in this refinement pass
- fundamental.py: reject duplicate reporting columns.
- services/symbol_validation_service.py: validated listing fallback.
- services/fundamental_data_service.py: stop argument retries after transport failure.
- services/analysis_service.py: expose missing ratios as partial-data warning.
- static/css/intelligence.css: shared spacing, scroll, sizing, assistant and Screener corrections.
- static/js/dashboard_page.js, static/js/screener_page.js: explicit saved-calculation freshness labels.
- static/js/shell.js, templates/base.html: remove duplicate assistant trigger.
- templates/dashboard.html: explain EOD versus Screener refresh scope.
- templates/screener.html: Vietnamese headers and keyboard-focusable metric descriptions.
- scripts/verify_ui_redesign.py: responsive and interaction checks.
- tests/test_symbol_reference_fallback.py, tests/test_fundamental_transport_fallback.py: focused backend regressions.
- docs/ui_redesign.md, docs/ui_refinement_validation.md: verification and scope.

Prior uncommitted redesign files remain part of the working tree: static/js/{analysis_page,chatbot,common,portfolio_page,reports_page,watchlist_page,news_components,ui_components}.js; static/css/components.css; templates/{ai_reports,portfolio,settings,stock_analysis,watchlist}.html; templates/components/{chatbot,news_monitor,portfolio_summary,sidebar}.html; tests/test_web_screener_ui_v1_1.py. Their shared-shell, structured-rendering and CRUD work is described in ui_redesign.md.

## Remaining integration constraints
KBS remains unreachable in this environment. First live requests can take several minutes because the provider library retries internally before fallback. VCI ratio period metadata is malformed for the observed ACB response; complete trustworthy ratio coverage is not verified. Core data retrieval does not require Ollama; AI interpretation is requested separately. No claim of production readiness or fully fresh data across all symbols.

## Final live results and AI correction
- Actual browser submission ACB completed: HTTP 200, 90 chart bars, last trading date 2026-11-19, no page JavaScript errors, all five tabs opened. Existing backend success semantics allow partial data; errors.fundamental explicitly reports unavailable valid ratios. This is a successful partial-data flow, not a claim of complete fundamental analysis.
- Real API payload was additionally replayed in browser-only tests at all six sizes and all five tabs: no document overflow/pageerror. analysis-after-* screenshots use this exact captured live payload with the final shell; analysis-live.png is the original live network run before removing the redundant header assistant button.
- Ollama /api/tags returned online with only glm-4.7-flash:latest. Chat used hardcoded llama3.2 and failed with HTTP 404. get_client now respects an explicit model or OLLAMA_MODEL; absent either it retains llama3.2 if installed, uses a sole installed model, or asks for configuration when ambiguous. No model downloaded, removed, or reconfigured.
- After correction, live chat called glm-4.7-flash:latest but timed out after 180 seconds (application 503). Successful live inference remains unverified. Added precise timeout message and display of backend errors in chat; no increase of timeout or change to inference parameters.
- Additional files: agent/ollama_client.py (model resolution and timeout), agent/chatbot.py (accurate error hint), static/js/chatbot.js (show actual error), tests/test_ollama_model_selection.py (selection/timeout regression).
- Images: verification/analysis-before.png, verification/analysis-live.png, verification/analysis-after-1440.png, verification/analysis-after-390.png, verification/dashboard-after.png.

Final verification: unittest discovery 20 passed; git diff --check passed. Browser 503 chat error display and re-enabled submit button verified with a controlled timeout response.
