"""One project configuration; legacy OLLAMA_MODEL cannot silently restore GLM."""
import json
from pathlib import Path
PATH=Path(__file__).resolve().parents[1]/'config/llm.json'
def settings():
 value=json.loads(PATH.read_text(encoding='utf8'))
 if value.get('max_parallel_generations')!=1:raise ValueError('AI Stock currently supports one generation at a time')
 return value
