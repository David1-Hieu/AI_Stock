# Vnstock 6 / Portfolio Intelligence migration — 2026-11-20

## Audit and plan executed
Flask app.py registers ai_routes, pages, features and the new intelligence blueprint. The UI is Jinja plus vanilla JS. SQLite persistence has v2 price/technical/scoring tables and separate holdings/watchlist. Technical and scoring calculations remain unchanged. All runtime Python sources were searched for old provider calls and model/training references; repository model searches included hidden files, the sibling project copy and project ZIP. No ML .pth/.pt, notebook, PhoBERT training code or label metadata was found. distutils-precedence.pth is Python environment configuration, not a model.

MarketDataService now routes to the Vnstock 6 adapter, which alone constructs Market(source). equity/index are selected explicitly; time is normalized to date, values numeric, ordered and deduplicated. Prices remain canonical thousand VND, indices points, per the installed Market.ohlcv docstring. Existing get_ohlcv(symbol, days, interval) remains; get_price_history and get_latest_price are available. The old direct DNSE SDK class is a compatibility wrapper over V6. Dead Quote/Finance helpers and deprecated Listing fallbacks were removed. Reference caches valid results and uses the configured source.

## Capability evidence from installed packages
- Shared environment: C:/Users/ASUS-PRO/.venv, Python 3.12; vnstock 6.0.1, vnstock-oapi 0.1.2, vnstock_quant 1.0.0.
- V6 reference.equity.list supports DNSE and SSI. FPT validation succeeded; ZZZ returned SYMBOL_NOT_FOUND.
- V6 fundamental statements/ratios have only FHSC routes in the installed registry. DNSE OHLCV authorization does not supply these statements. FUNDAMENTAL_DATA_SOURCE is intentionally unset until a working financial source is configured. Missing data is shown explicitly, with no legacy scraping fallback and no synthetic ratios. Adapter dispatch is tested; live FHSC normalization/coverage remains unverified.
- Reference.company.news has route=None and no source. There is no working V6 News API in this installation. No company.news call is fabricated.
- vnstock_quant risk catalog includes annual_volatility and max_drawdown; both were executed successfully. The extra risk endpoint and Portfolio panel describe position-level close-price statistics, not aggregate portfolio risk; price adjustment status is unverified. Existing scoring is unaffected.

## New architecture
NewsProvider -> PortfolioNewsService -> StockNewsMatcher -> SentimentPredictor -> NewsImpactService -> database.news -> intelligence APIs / Portfolio / Chatbot.

NewsProvider is a Protocol; production defaults to UnavailableNewsProvider with available=false / news_provider_not_configured. A future official adapter must implement status and fetch_latest and be wired in get_news_provider. No news is seeded in production. Refresh is explicit through POST /api/portfolio/news/refresh; GET does not download news or perform sentiment inference. No background job was added.

Matcher supports exact ticker boundaries, explicit source symbols and injectable company aliases (HPG/FPT/MBB MVP). Additional VN30 aliases can be supplied without touching Flask routes. This is heuristic matching, not entity disambiguation.

Sentiment uses a thread-safe lazy singleton. Missing/corrupt/incomplete model state does not crash Flask. CPU and optional CUDA paths are implemented; actual inference cannot be validated without the missing checkpoint and training metadata. torch/transformers are declared in requirements but are not installed merely to guess an absent model. No new model was downloaded or trained.

A supported inference metadata file must explicitly specify architecture, num_labels, base_checkpoint, tokenizer, label_mapping, max_length, preprocessing and state_dict_key. Current supported loader is AutoModelForSequenceClassification with an explicit 3-label mapping; any custom head requires its actual training architecture. Current preprocessing implementation only accepts explicit identity; a segmented/custom preprocessing requirement is reported as training_preprocessor_required, never silently substituted. Config/tokenizer must be prepared locally. Loading uses torch.load(weights_only=True), strict state_dict, eval/no_grad, model hash + metadata/config/vocabulary version. Model weights and .env patterns are ignored by Git.

Output probabilities describe news emotion only. sentiment_score = positive_prob - negative_prob. Impact = abs(score) * confidence * recency * 100; recency halves every 24 hours. LOW <40, MEDIUM <70, HIGH <85, CRITICAL >=85. Read-time impact is decayed again. Alerts record the impact at analysis time; historical alerts remain until marked read. No price prediction is claimed.

SQLite adds news_articles, news_sentiments, news_alerts with indexes and unique identities, through idempotent init_db. Same source/id/symbol is upserted. Inference is reused across articles/symbols with identical content hash and model version. No existing table or historical holding is deleted. News URL is persisted unchanged when valid HTTP(S); missing/unsafe URLs have no original-link button.

Chatbot resolves selected news_id server-side; it does not trust client sentiment/title/impact fields as database facts. Context includes bounded portfolio/watchlist, v2 snapshots, saved screening fundamentals, recommendations, portfolio/current-symbol news, sentiment summary and alerts. Missing ratios are explicit; no financial download is initiated by a chat. News text is treated as untrusted data in the system prompt. JSON is bounded structurally rather than cut mid-object.

## APIs
- GET /api/ai/sentiment/status
- GET /api/news/<symbol>
- GET /api/portfolio/news
- POST /api/portfolio/news/refresh
- GET /api/portfolio/news/alerts
- POST /api/news/alerts/<id>/read
- GET /api/portfolio/risk (optional, up to 15 positions; not an aggregate)
- Existing /api/chat accepts optional integer news_id; all previous URLs remain.

## Configuration
Use .env.example. Existing credentials are consumed by vnstock-oapi; no key needs to be re-entered for this migration. MARKET_DATA_SOURCE defaults dnse. FUNDAMENTAL_DATA_SOURCE and REFERENCE_INDEX_SOURCE require separately supported sources; no account is silently switched. SENTIMENT_MODEL_PATH and SENTIMENT_METADATA_PATH may be repository-relative; SENTIMENT_DEVICE is auto/cpu/cuda. SENTIMENT_MAX_LENGTH, if set, must agree with training metadata. Restart the application after changing checkpoint/metadata (failed lazy loads are cached). NEWS_PROVIDER=none documents the current unavailable adapter; another provider requires a real adapter, not just changing this label.

## Verification and limits
- Live service FPT OHLCV: 15 rows for 2026-11-01..2026-11-20; required internal columns present, last close 45.0 (thousand VND).
- Live /api/analysis-data/FPT?chart_days=90: HTTP 200, 90 bars, technical date 2026-11-20; partial fundamental warning remains.
- Live Screener FPT: HTTP 200, count 1. Financial coverage remains limited by source availability.
- 49 standalone test files passed under V6; 34 unittest discovery tests passed again after final cache/context additions.
- Playwright Edge: 42 responsive page views, Portfolio/Watchlist CRUD, Screener controls, tabs and safe AI rendering. Additional News fixture test verifies original URL, safe text and news_id sent by Hỏi AI. Fixtures only exist in tests.
- SQLite migration repeated without losing holdings; portfolio valuation fixture (10 shares, cost 40, quote 45) returns market_value 450 and P/L 12.5%.
- pip check: no broken requirements. Legacy runtime Quote/Listing/Finance/Vnstock and .history() usages no longer found.
- Ollama online with glm-4.7-flash:latest; real POST /api/chat with new context still timed out at 180 seconds (503), not a successful inference.
- CPU PhoBERT inference, corrupt binary checkpoint handling with a real architecture, live news ingestion, live FHSC fundamental coverage and complete model quality are NOT certified: model/metadata/provider capabilities are absent.

## Files
Migration: data/providers/{vnstock_provider,dnse_provider}.py; services/{market_data_service,reference_service,symbol_validation_service,fundamental_data_service}.py; dead helpers removed from technical.py/fundamental.py.
Intelligence: ai/sentiment/predictor.py, services/{news_provider,news_matcher,news_impact_service,portfolio_news_service,quant_analytics_service}.py, database/news.py, routes/intelligence.py.
Integration: app.py, database/__init__.py, routes/features.py, agent/chatbot.py, static/js/{news_components,chatbot,portfolio_page}.js, templates/{portfolio,components/news_monitor}.html.
Configuration/docs: requirements.txt, .env.example, .gitignore, run.ps1, README.md, this document.
Tests: tests/test_intelligence_v6.py; provider/reference legacy tests migrated to V6 contracts; tests/smoke_data_layer.py; scripts/verify_ui_redesign.py.

Final live checks: forced-refresh Screener FPT returned HTTP 200/count 1. RS coverage was 0 because the isolated test DB had no benchmark history; RS was not fabricated. /api/portfolio/risk returned HTTP 200 with vnstock_quant statistics over 251 daily returns for FPT. Portfolio UI screenshot with a genuinely empty temporary DB: verification/portfolio-v6.png. Screener now shows a data-coverage warning when no V6 fundamental source is configured. Final git diff --check passed.
