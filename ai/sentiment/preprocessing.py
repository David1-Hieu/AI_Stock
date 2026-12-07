"""Online subset of text_preprocessing_eda.ipynb cell 8 (no EDA/CSV).
Clean once BEFORE optional word_tokenize. Never clean segmented output.
"""
import html
import re
import unicodedata

VERSION = "notebook-clean-v1"
URL_PATTERN = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
EMAIL_PATTERN = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
INVISIBLE_PATTERN = re.compile(r"[\u200b-\u200d\ufeff]")
CONTROL_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
REPEAT_PUNCT_PATTERN = re.compile(r"([!?.;,])\1{2,}")
WHITESPACE_PATTERN = re.compile(r"\s+")


def clean_text(value):
    if value is None:
        return ""
    s = unicodedata.normalize("NFC", html.unescape(str(value)))
    s = INVISIBLE_PATTERN.sub("", s)
    s = CONTROL_PATTERN.sub(" ", s)
    s = HTML_TAG_PATTERN.sub(" ", s)
    s = URL_PATTERN.sub(" url ", s)
    s = EMAIL_PATTERN.sub(" email ", s)
    s = s.replace("_", " ")
    s = REPEAT_PUNCT_PATTERN.sub(r"\1", s)
    return WHITESPACE_PATTERN.sub(" ", s).strip()


def prepare_text(text, mode="clean_text_v1", segment=False):
    cleaned = clean_text(text) if mode == "clean_text_v1" else text.strip()
    prepared = cleaned
    if cleaned and segment:
        from underthesea import word_tokenize
        prepared = word_tokenize(cleaned, format="text")
    return {"cleaned": cleaned, "tokenizer_text": prepared, "word_segmentation": segment}
