# Investment Intelligence UI

Flask/Jinja and existing APIs remain the runtime. No financial model, database schema,
recommendation rules were changed for this redesign. Provider fallback corrections are documented in ui_refinement_validation.md.

## Frontend entry points
- `templates/base.html`, `components/sidebar.html`: shared shell, ticker search and navigation.
- `static/css/intelligence.css`: product tokens, responsive layouts and component styling.
- `static/js/ui_components.js`: signal labels, score meters, allocation, safe Markdown and UI states.
- `dashboard_page.js`: independent summary, portfolio, watchlist and persisted VNINDEX history loads.
- `watchlist_page.js`, `portfolio_page.js`, `reports_page.js`: CRUD, allocation and research views.
- `chatbot.js`, `news_components.js`: existing chat API, safe citation links, future news adapter.

## Data semantics
The chart uses persisted closing prices; no live-market claim is made. Portfolio values
retain the provider price unit because the current API has no reliable currency/unit
metadata. Missing quotes suppress total market value, P/L and weights. Portfolio return
history is not fabricated. Recommendation labels translate backend actions; Ollama is
an explanation layer. News and sentiment remain visibly unavailable.

## Checks
Run `python -m unittest discover -s tests -p "test_*.py"` and the standalone test scripts.
Optional browser QA: install Playwright into an isolated test environment (Edge already
installed), then run `python scripts/verify_ui_redesign.py`. It starts a temporary Flask
server, isolates SQLite writes, checks seven routes at six viewport sizes, exercises
CRUD, and mocks external AI responses only within browser tests. It checks Analysis tabs,
AI response rendering and unsafe citation rejection. No test fixture is shipped in the UI.

## Verification limits
External market provider freshness and actual model inference depend on local credentials,
network and Ollama availability. Browser regression uses controlled AI responses; it does
not certify live inference quality. Inter is the preferred system font with local fallbacks;
no third-party font CDN is needed. Markdown supports headings, paragraphs, lists, code and
bold; arbitrary HTML is rendered as text.
