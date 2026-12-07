# Manual PhoBERT integration — 2026-11-21

## Training evidence and restored model

Read training notebook model_prepare/2_0_model_prototyping_ipynb.ipynb: cells 9/11 use raw title strings, AutoTokenizer vinai/phobert-base, truncation=True, padding=True and max_length=256; cell 12 uses AutoModelForSequenceClassification(num_labels=3); cell 18 saves model.state_dict(). EDA preprocessing is not called by this training flow. No word segmentation/stopword pipeline is added at inference.

Checkpoint model_prepare/phobert_finetuned.pth exists (540,087,683 bytes). Existing predictor loads locally prepared config/tokenizer and weights with CPU map_location, weights_only=True and strict state dict matching, then eval/no_grad. It is reused by the manual endpoint rather than implementing another model service.

Labels 0=negative, 1=neutral, 2=positive were explicitly confirmed earlier by the dataset owner and recorded in metadata. Notebook classification_report target_names lists the outer labels in the opposite order; those display names are not used as executable label mapping.

## UI and API

POST /api/ai/sentiment/predict accepts JSON {"text":"..."}. It rejects missing/non-string/blank text and content over 5000 characters before model loading. It returns label, label_vi, three probabilities, confidence, sentiment_score and model_version. Missing/unloadable model returns 503 with a safe reason; no server path or exception text is exposed. Input is passed unchanged to the existing tokenizer. Long content is truncated to training max_length (256 tokens).

The analysis page has an independent sentiment form, available with or without a selected ticker. No sentiment status/model loading is triggered on page entry; prediction runs only on submit. Busy requests are deduplicated, errors are displayed in the sentiment panel, and results use textContent. Vietnamese labels and probabilities are displayed. The form does not request market prices, financial statements or Ollama. Paragraphs are accepted, with an explicit note that training used titles and inference only reads the first 256 tokens.

## Pipeline parity — scope and limitation

No final_dataset.csv, raw_dataset.csv, exported held-out test file or labeled dataset was found under model_prepare or the repository dataset-name scan. Therefore no original held-out examples or ground-truth labels could be selected. This remains the uncompleted portion of the requested dataset validation. Supply the local path to final_dataset.csv or an exported test set with title/label to complete it; keys are not needed in chat. The notebook defines the held-out split with test_size=.2, stratify=label, random_state=42.

The following are supplemental smoke inputs, NOT held-out test examples. Ground truth is unknown and no accuracy is claimed. The reference independently restores the same checkpoint and uses notebook-equivalent batched tokenization with padding=True; the real web API uses the production predictor. Both predicted indices and probabilities were compared.

| Input | Actual label | Reference prediction | Web prediction | Max probability difference |
|---|---|---|---|---:|
| Doanh nghiệp bị xử phạt do vi phạm công bố thông tin | Unknown (not dataset) | negative | negative | 0 |
| Thông báo lịch họp đại hội cổ đông | Unknown (not dataset) | neutral | neutral | 9.31322574615e-10 |
| Lợi nhuận doanh nghiệp tăng trưởng mạnh | Unknown (not dataset) | positive | positive | 0 |

Real Edge browser submitted all three texts over HTTP and displayed matching Vietnamese labels. Screenshot: docs/verification/manual-sentiment.png. Full comparison: docs/verification/manual-sentiment-parity.json.

## Regression

65 unittest tests passed. New tests cover input validation before loading, exact input preservation, Vietnamese labels, and safe model-unavailable handling. Real model/API/browser parity passed with maximum probability difference below 1e-4 (observed max about 9.31e-10).

The controlled browser regression also passed: charts render before financial intent, no BCTC request on price-only entry, sentiment works while BCTC is pending without increasing BCTC request count, repeated financial clicks deduplicate, late ACB cannot overwrite HPG, and financial failure leaves the chart usable. Those controlled fixtures are separate from the real-model smoke test. Price and BCTC backend services were not changed in this task.

## Windows configuration and demo

In project .env (already ignored by Git), set:

    SENTIMENT_MODEL_PATH=model_prepare/phobert_finetuned.pth
    SENTIMENT_METADATA_PATH=ai/sentiment/phobert_metadata.json
    SENTIMENT_DEVICE=auto

Paths are repository-relative; an absolute path such as D:/Models/phobert_finetuned.pth also works. Keep the matching metadata and tokenizer assets. If assets are missing, run scripts/prepare_sentiment_assets.py with the shared environment Python. No base weights are downloaded by that preparation script. Restart the backend after changing model configuration because the predictor is loaded once per process.

Run .\run.ps1 from project root. Open http://127.0.0.1:5000/analysis (or /analysis/HPG), scroll to Phan tich cam xuc tin tai chinh, enter a title and press Phan tich tin. No separate frontend server is needed. Use the shared C:/Users/ASUS-PRO/.venv/Scripts/python.exe, not the old project venv.

## Files changed

- routes/intelligence.py: manual prediction endpoint.
- templates/stock_analysis.html: independent sentiment form and script inclusion.
- static/js/manual_sentiment.js: submission, states and safe rendering.
- tests/test_manual_sentiment.py: backend input/error contracts.
- scripts/verify_manual_sentiment.py: real checkpoint reference/API/browser parity.
- scripts/verify_finance_loading_ui.py: sentiment independence regression while financial requests are pending.
- docs/manual_phobert_integration.md and verification artifacts: evidence and dataset limitation.
