# FHSC market integration — 2026-11-21

## Runtime and source contract

Read AGENTS.md; retained the existing shared Python environment instead of upgrading the old project venv. Verified Python 3.12.10, vnstock 6.0.1, vnstock-oapi 0.1.2. The app is Flask + Jinja + plain JavaScript/SVG, with no separate frontend build server.

Official references:
- https://vnstocks.com/docs/vnstock/v6/cai-dat
- https://www.vnstocks.com/docs/vnstock/v6/thi-truong-market

Calls use Market("fhsc").equity(symbol).ohlcv(start=..., end=..., interval="1D", compat="v5"). Vnstock's documented output is time/open/high/low/close/volume; stock OHLCV prices are thousand VND and volume is shares. Time is converted to Asia/Ho_Chi_Minh before extracting trading dates. Bars are sorted ascending, duplicate dates removed, and invalid/nonfinite/negative-volume or inconsistent OHLC bars excluded. No extra price multiplier is applied.

FHSC does not support reference.equity.list. Symbol validation therefore uses Reference("fhsc").company(symbol).info() when the list route reports UnsupportedError, and verifies the returned symbol. No static list is used as proof a symbol exists.

## Changed files

- data/providers/vnstock_provider.py: explicit output compatibility, finite/OHLC checks.
- services/market_data_service.py: repository .env path, safe specific errors, daily deduplication.
- services/analysis_service.py: source/unit metadata, preserve valid OHLC bars even if an optional indicator is missing.
- services/symbol_validation_service.py: FHSC company profile validation and safe credential messages.
- routes/features.py: scope=technical on the existing analysis-data endpoint; skips slow financial reports while retaining technical scores.
- static/js/analysis_page.js: SVG candlesticks/volume with tooltips, source and units; technical-first load, financial reports loaded on their tab.
- .env.example: MARKET_DATA_SOURCE=fhsc and an empty FHSC_API_KEY.
- .env: selected fhsc; preserved existing credentials. File is ignored by Git.
- tests/test_fhsc_market.py: symbol routing, units/time/order, invalid data, redaction/errors, profile validation and technical API isolation.
- scripts/verify_fhsc_market.py: live-only verification of HPG/ACB/MBB, exits nonzero on failures and never prints credentials.

## Windows setup and run

In the project .env, set MARKET_DATA_SOURCE=fhsc and set FHSC_API_KEY to your own key. Environment variables take precedence over .env. Do not commit .env or put the key in frontend code. Restart the backend after changing environment values.

From the project directory, run .\run.ps1. It uses C:\Users\ASUS-PRO\.venv\Scripts\python.exe and checks dependencies/version. Frontend is served by this same Flask process at http://127.0.0.1:5000; no npm command is needed.

Open /analysis, enter HPG, click Phan tich, then open the technical tab. Repeat with ACB and MBB. The chart header identifies the symbol and vnstock6:fhsc; hovering a candle/volume bar shows its OHLCV and date.

One live verification command from project root:

    & "$env:USERPROFILE\.venv\Scripts\python.exe" .\scripts\verify_fhsc_market.py

## Verification

56 unittest tests passed. Errors for absent credentials, rejected credentials, rate limiting, unavailable provider and invalid/empty data are tested offline using mocks; those are not evidence of successful live connectivity.

Real FHSC connectivity DID succeed in this environment for all three symbols: 90 daily candles each, 2026-07-15 through 2026-11-20. Last closes/volumes: HPG 20.45 / 15,652,000; ACB 19.60 / 9,978,900; MBB 18.25 / 13,388,200 (prices thousand VND, volumes shares).

Live Edge test entered HPG then ACB then MBB through the form on port 5000. Each API response identified vnstock6:fhsc; each rendered 90 candles and 90 volume bars for the selected symbol. Final run had no JavaScript errors. Screenshots: docs/verification/fhsc-HPG.png, fhsc-ACB.png, fhsc-MBB.png.

The first full-analysis attempt was delayed by financial statement pagination, so technical-first loading was added. Financial ingestion/normalization correctness is outside this task. PhoBERT and news code were not changed.
