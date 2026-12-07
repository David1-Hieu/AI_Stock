"""Download only config/tokenizer proven by the training notebook, never base weights."""
from pathlib import Path
from transformers import AutoConfig, AutoTokenizer
ROOT = Path(__file__).resolve().parents[1]

def main():
    destination = ROOT / "ai/sentiment/assets/phobert-base"
    destination.mkdir(parents=True,exist_ok=True)
    config = AutoConfig.from_pretrained("vinai/phobert-base",trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained("vinai/phobert-base",trust_remote_code=False)
    config.save_pretrained(destination)
    tokenizer.save_pretrained(destination)
    print("Prepared config and tokenizer for vinai/phobert-base; base weights not downloaded.")
if __name__ == "__main__": main()
