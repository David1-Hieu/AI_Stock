# PhoBERT checkpoint audit

Checkpoint: `model_prepare/phobert_finetuned.pth` (540,087,683 bytes). Static inspection found a bare state_dict with 12 RoBERTa encoder layers, embeddings [64001, 768], position embeddings [258, 768], and classifier output [3, 768]. Stored CUDA tensors are loaded on CPU with weights_only=True and strict=True.

## Training evidence

`model_prepare/2_0_model_prototyping_ipynb.ipynb` uses vinai/phobert-base, AutoModelForSequenceClassification(num_labels=3), AutoTokenizer, title inputs, truncation and max_length=256. It saves model.state_dict(). Training does not call the separate EDA cleaner or a word segmenter, so inference preserves title inputs.

The dataset owner explicitly confirmed: 0 = negative, 1 = neutral, 2 = positive. The notebook classification_report target_names lists the opposite outer labels; its displayed positive/negative class names must therefore be interpreted with care. Executable metadata records the owner-confirmed mapping.

No final_dataset.csv or raw_dataset.csv was found in model_prepare at audit time. Recorded notebook metrics are not an independent evaluation of this deployed checkpoint.

## Runtime

Metadata: ai/sentiment/phobert_metadata.json. Local config/tokenizer assets are prepared with scripts/prepare_sentiment_assets.py; no base weights are downloaded. Assets and checkpoint files are ignored by Git. Flask loads local assets only, applies softmax, and maps probabilities using the confirmed labels. News inference uses title only to match training.

## Verification (2026-11-20)

Real checkpoint loaded successfully with strict state_dict matching on CPU. Three Vietnamese title smoke inputs returned finite, normalized probabilities and negative/positive/neutral respectively. Flask GET /api/ai/sentiment/status returned HTTP 200, available=true, loaded=true, device=cpu. All 13 tests in tests/test_intelligence_v6.py passed; pip check reported no broken requirements. This smoke test does not measure dataset accuracy. Live news ingestion still requires an available news provider.
