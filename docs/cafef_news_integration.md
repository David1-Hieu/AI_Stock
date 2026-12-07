# CafeF RSS integration — 2026-11-20

## Architecture

CafeFRSSNewsProvider implements the existing NewsProvider boundary. PortfolioNewsService still owns portfolio filtering, StockNewsMatcher, title-only PhoBERT, impact scoring and existing SQLite persistence. No new tables or second scheduler were added. Ollama and fundamental code were not changed.

RSS: https://cafef.vn/thi-truong-chung-khoan.rss

Transport uses requests with connect/read timeouts of 5/15 seconds, then feedparser on response bytes. Only RSS is fetched by the provider, never article bodies. URL is external_id. HTML summaries become plain text; absent summary is None at the provider boundary (existing DB stores empty strings). Dates require timezone and are converted to UTC. Missing/invalid dates are rejected and counted, never replaced with fetch time. Fetch failures expose rss_fetch_failed and can recover on the next refresh.

Existing uniqueness remains (source, external_id, symbol), sentiment (news_id, model_version, content_hash), and alert (news_id). One article matched to multiple holdings has a per-symbol row but can reuse inference. Refresh statistics distinguish fetched items, matched items, new per-symbol articles, actual model calls, duplicates and alerts. Impact is recalculated before alert creation to avoid stale cached severity.

## Configuration and use

NEWS_PROVIDER=cafef_rss
CAFEF_RSS_URL=https://cafef.vn/thi-truong-chung-khoan.rss
NEWS_FETCH_LIMIT=50
NEWS_REFRESH_MINUTES=30

Dependency: feedparser>=6.0.14,<7. No API key required.

Add a holding with positive quantity, then use Portfolio > Cap nhat tin, or POST /api/news/refresh. The existing POST /api/portfolio/news/refresh remains supported. GET /api/portfolio/news and GET /api/portfolio/news/alerts expose saved data. Original links retain RSS URLs and use _blank with noopener noreferrer. Ask AI retains the server-owned news_id context path.

The existing python -m monitoring.scheduler process now registers an interval news job, default 30 minutes, min 5 minutes, max_instances=1 and coalesce=True. The scheduler must be running; this change does not install an OS background service. Main now loads project .env and initializes the DB before scheduling.

## Files changed for this task

- services/cafef_news_provider.py: new RSS adapter.
- services/news_provider.py: configured provider factory and process-local status.
- services/portfolio_news_service.py: retry handling and refresh counters.
- database/news.py: identity lookup and alert insert result; no schema change.
- routes/intelligence.py: refresh endpoint alias.
- monitoring/scheduler.py: job registration in existing scheduler.
- static/js/news_components.js: unavailable text, timezone-aware publication display and async refresh button fix.
- templates/components/sidebar.html: active news navigation.
- requirements.txt, .env.example and local .env: provider/dependency configuration.
- tests/test_cafef_news.py, tests/test_intelligence_v6.py: offline tests and explicit unavailable-provider fixture.
- scripts/verify_cafef_live.py: opt-in real RSS/model/browser integration with a temporary SQLite portfolio.
- docs/verification/cafef-live-result.json and cafef-live-portfolio.png: live evidence.

## Verification

45 unittest tests passed, including 11 new CafeF/scheduler tests. Automated RSS tests mock HTTP; they do not require Internet. Existing browser regression passed 42 responsive route views plus portfolio/watchlist CRUD, safe AI rendering and Ask AI news_id behavior. pip check and git diff --check passed.

Live integration on 2026-11-20 used actual RSS, actual checkpoint and a temporary FPT holding:
- fetched 50 RSS items;
- matched and stored 7 FPT articles;
- performed 7 title inferences with normalized probabilities;
- created 2 HIGH-impact alerts;
- second refresh: 0 new rows, 0 model calls, 0 new alerts, 7 duplicates reused;
- Edge rendered real news cards and opened the original CafeF FPT article in a new tab;
- UI refresh completed without JavaScript errors.

The main project DB currently has no eligible holdings: its refresh correctly performs no fetch/inference. Test FPT positions were not inserted into the user's portfolio. Add actual holdings and refresh to populate its news.

## Remaining limits

Ollama timeout remains a separate known issue; it does not block news ingestion. Fundamental configuration is unchanged. Scheduler code is integrated but needs its existing process to run. Live RSS contents change over time; the optional manual test requires an FPT article currently present. PhoBERT accuracy was not re-evaluated on a labeled dataset in this task.
