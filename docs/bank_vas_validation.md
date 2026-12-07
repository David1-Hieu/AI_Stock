# ACB bank VAS mapping verification — 2026-11-21

All amounts below are VND from FHSC wide payloads. Period 2026-Q3. Stored source payload -> helper field_evidence -> endpoint -> rendered Vietnamese money strings were compared. Negative signs are preserved.

| Field | VAS id | Period | Source VND | UI |
|---|---|---|---:|---|
| toi | IS_TOTAL_OPERATING_INCOME | 2026-Q3 | 9,898,101,000,000 | 9,90 nghìn tỷ đ |
| nii | IS_NET_INTEREST_INCOME | 2026-Q3 | 8,195,351,000,000 | 8,20 nghìn tỷ đ |
| pre_provision_profit | IS_OPERATING_PROFIT_BEFORE_PROVISION_FOR_CREDIT_LOSSES | 2026-Q3 | 6,813,193,000,000 | 6,81 nghìn tỷ đ |
| provision_expense | IS_PROVISION_FOR_CREDIT_LOSSES | 2026-Q3 | -933,830,000,000 | -933,83 tỷ đ |
| profit_before_tax | IS_PROFIT_BEFORE_TAX | 2026-Q3 | 5,879,363,000,000 | 5,88 nghìn tỷ đ |
| profit_after_tax_parent | IS_PROFIT_AFTER_TAX_FOR_SHAREHOLDERS_OF_PARENT_COMPANY | 2026-Q3 | 4,698,837,000,000 | 4,70 nghìn tỷ đ |
| total_assets | BS_TOTAL_ASSETS | 2026-Q3 | 1,104,379,502,000,000 | 1.104,38 nghìn tỷ đ |
| customer_loans_gross | BS_LOANS_TO_CUSTOMERS_GROSS | 2026-Q3 | 765,614,415,000,000 | 765,61 nghìn tỷ đ |
| loan_loss_allowance | BS_PROVISION_LOANS_TO_CUSTOMERS | 2026-Q3 | -8,270,552,000,000 | -8,27 nghìn tỷ đ |
| customer_deposits | BS_CUSTOMER_DEPOSITS | 2026-Q3 | 596,302,324,000,000 | 596,30 nghìn tỷ đ |
| total_liabilities | BS_TOTAL_LIABILITIES | 2026-Q3 | 1,000,366,370,000,000 | 1.000,37 nghìn tỷ đ |
| owners_equity | BS_EQUITY | 2026-Q3 | 104,013,132,000,000 | 104,01 nghìn tỷ đ |
| investment_securities | BS_INVESTMENT_SECURITIES | 2026-Q3 | 181,641,412,000,000 | 181,64 nghìn tỷ đ |
| interbank_liabilities | BS_PLACEMENTS_AND_BORROWINGS_FROM_CREDIT_INSTITUTIONS | 2026-Q3 | 164,768,889,000,000 | 164,77 nghìn tỷ đ |
| issued_papers | BS_VALUABLE_PAPERS_ISSUED | 2026-Q3 | 210,711,498,000,000 | 210,71 nghìn tỷ đ |
| operating_cash_flow | CF_NET_CASH_FLOWS_FROM_OPERATING_ACTIVITIES | 2026-Q3 | -3,317,232,000,000 | -3,32 nghìn tỷ đ |
| investing_cash_flow | CF_NET_CASH_FLOWS_FROM_INVESTING_ACTIVITIES | 2026-Q3 | -393,464,000,000 | -393,46 tỷ đ |
| financing_cash_flow_explicit | CF_NET_CASH_FLOWS_FROM_FINANCING_ACTIVITIES | 2026-Q3 | 330,000,000,000 | 330,00 tỷ đ |
| change_customer_loans | CF_INCREASE_DECREASE_IN_LOANS_TO_CUSTOMERS | 2026-Q3 | -19,855,112,000,000 | -19,86 nghìn tỷ đ |
| change_customer_deposits | CF_INCREASE_DECREASE_IN_CUSTOMER_DEPOSITS | 2026-Q3 | 19,698,722,000,000 | 19,70 nghìn tỷ đ |

## Formula scope and missing data

The existing bank metrics reader consumes provider ratios, and the scorer defines thresholds/weights but does not define new financial formulas. No new ratio was synthesized. NIM, CIR, LDR, NII growth, profit growth, credit growth, deposit growth and provision growth remain null when absent from FHSC ratios; missing_reasons and metric_requirements are returned.

| Metric | Inputs required | Period/scope decision still needed |
|---|---|---|
| NIM | Net interest income + average interest-earning assets | Asset categories, quarter annualization versus TTM, averaging dates |
| CIR | Operating expenses + total operating income | Sign convention and quarter versus TTM |
| LDR | Gross customer loans + customer deposits | Simple ratio versus regulatory scope, same balance date |
| NII growth | NII in current and comparison periods | QoQ versus YoY and nonpositive base policy |
| Profit growth | Parent PAT (or total PAT/PBT if explicitly chosen) in two periods | Profit definition and QoQ/YoY |
| Credit/deposit growth | Gross loans/customer deposits at current and comparison balance dates | QoQ, prior year-end or YoY and scope |
| Provision growth | Signed provision expense in two periods | Signed versus absolute growth, comparison period |

ACB dividends_income remains null: FHSC exposes combined capital-contribution/long-term-investment income, which is broader than dividends alone. operating_profit_before_working_capital remains null because the matching subtotal is absent in the direct cash-flow template. These are not replaced with zero.

## Results

ACB score remains 65: ROE 17.5577% -> rule score 65, configured weight .15; ROA 1.6535% -> 65, weight .10. Existing available-weight normalization gives .6/.4 and score 65. partial_assessment=true is displayed; no new formula or score weight was introduced. HPG regression endpoint/UI score remains 77, P/E 13.11 and ROE 12.62%.

Source balance identity: 1,104,379,502,000,000 = 1,000,366,370,000,000 + 104,013,132,000,000. Cash identity: ending minus beginning = -3,380,919,000,000 = CFO -3,317,232,000,000 + CFI -393,464,000,000 + CFF 330,000,000,000 + FX -223,000,000. Explicit CFF uses CF_NET_CASH_FLOWS_FROM_FINANCING_ACTIVITIES, never the net-change row.

## Validation and implementation

62 unittest tests passed. Live Edge financial-load requests for ACB and HPG both returned final HTTP 200; ACB cell checks passed and HPG ratios/score matched the actual response. Proof: docs/verification/acb-vas-cell-checks.json, finance-browser-payload-ACB.json, finance-browser-payload-HPG.json, finance-ui-ACB.png, finance-ui-HPG.png, bank-vas-browser.log.

Shared mapping: services/financial_statement_ids.py; gateway normalization: services/fundamental_data_service.py; all three bank helpers use the same row lookup. Source id remains intact alongside explicit legacy item_id alias. Source values, units and period columns are not scaled or sign-flipped. Returned field_evidence gives exact VAS id/unit/period/value or a missing-item reason. No generic HPG metric is remapped based only on a bank label.

Several preliminary live calls encountered NetworkError or HTTP 429. These are retained as failed attempts, not used as proof of successful financial retrieval. Final UI verification ran sequentially. Valid page traversal is preserved; no history-period cap was added.

## Final measured ACB browser endpoint

GET /api/analysis-data/ACB?chart_days=90 returned HTTP 200, 61 FHSC HTTP requests, 103.031 seconds. This is measured by server request hooks, not estimated from log timestamps. The earlier baseline 62 / 102.5 seconds included first symbol-profile validation; this browser financial request had already validated the symbol during the technical request, so its 61 excludes that profile request. There is no demonstrated speed improvement from this mapping-only change; pagination/history requirements are preserved.

Cache remains request-local. Income/quarter and cash_flow/quarter reuse loaded frames in bank helpers; annual ratio fallback reuses ratio/year. Balance/quarter is a distinct report period from balance/year and still fetches legitimately. Cache behavior is covered by the Flask request reuse/isolation test and the gateway traces from the preceding endpoint audit. No additional gateway or network call was added by VAS normalization or field_evidence.

Files: services/financial_statement_ids.py (new); services/fundamental_data_service.py; services/bank_income_statement.py; services/bank_balance_sheet.py; services/bank_cash_flow.py; services/bank_financial_metrics.py; static/js/analysis_page.js; tests/test_bank_vas_ids.py; scripts/verify_finance_browser.py and verification artifacts.
