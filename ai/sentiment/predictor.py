"""Fail-safe, lazy PhoBERT inference. Metadata must come from training, never guessed."""
import hashlib
import json
import logging
import os
import threading
from pathlib import Path
from functools import lru_cache
from importlib.metadata import version as package_version
from .preprocessing import prepare_text, VERSION as PREPROCESSING_VERSION
logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
LABELS = {"positive", "neutral", "negative"}

DEFAULT_MODEL = "ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth"
DEFAULT_METADATA = "ai/sentiment/phobert_metadata.json"
DEFAULT_ASSETS = "ai/sentiment/models/phobert_finetuned"

class SentimentUnavailable(RuntimeError): pass

def segmentation_enabled(meta):
    value = os.getenv("SENTIMENT_WORD_SEGMENTATION", str(meta.get("word_segmentation", False))).strip().lower()
    if value not in {"true","false","1","0"}:raise ValueError("Invalid segmentation setting")
    return value in {"true","1"}


class SentimentPredictor:
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.device = None
        self.reason = "not_loaded"
        self.missing_dependency = None
        self.version = None
        self.checkpoint_sha256 = None
        self.preprocessing_mode = None
        self.word_segmentation = False
        self._attempted = False
        self._lock = threading.RLock()
    def _path(self, value):
        path = Path(value).expanduser()
        return path if path.is_absolute() else ROOT/path
    def _load(self):
        with self._lock:
            if self._attempted: return
            self._attempted = True
            model_path = os.getenv("SENTIMENT_MODEL_PATH", DEFAULT_MODEL)
            metadata_path = os.getenv("SENTIMENT_METADATA_PATH", DEFAULT_METADATA)
            if not model_path or not self._path(model_path).is_file():
                self.reason = "model_not_found";return
            if not metadata_path or not self._path(metadata_path).is_file():
                self.reason = "training_metadata_missing";return
            try:
                meta = json.loads(self._path(metadata_path).read_text(encoding="utf-8"))
                required = {"architecture","num_labels","base_checkpoint","tokenizer","label_mapping","max_length","preprocessing","state_dict_key"}
                if not required.issubset(meta):
                    self.reason = "training_metadata_incomplete";return
                # This is an explicitly supported loader, not an inference about an unknown checkpoint.
                if meta["architecture"] != "AutoModelForSequenceClassification":
                    self.reason = "architecture_not_supported";return
                if not isinstance(meta["label_mapping"], dict):
                    self.reason = "label_mapping_unverified";return
                mapping = {int(k):v for k,v in meta["label_mapping"].items()}
                if set(mapping) != {0,1,2} or set(mapping.values()) != LABELS:
                    self.reason = "label_mapping_invalid";return
                if meta["preprocessing"] not in {"identity","clean_text_v1"}:
                    self.reason = "training_preprocessor_required";return
                segment = segmentation_enabled(meta)
                if segment:package_version("underthesea")
                length = int(meta["max_length"])
                configured = os.getenv("SENTIMENT_MAX_LENGTH", "")
                if length < 1 or (configured and int(configured) != length):
                    self.reason = "max_length_mismatch";return
                import torch
                from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer
                requested = os.getenv("SENTIMENT_DEVICE", "auto")
                device = ("cuda" if torch.cuda.is_available() else "cpu") if requested == "auto" else requested
                if device not in {"cpu","cuda"} or (device=="cuda" and not torch.cuda.is_available()):
                    self.reason = "device_unavailable";return
                # Require locally prepared tokenizer/config; Flask never downloads arbitrary model code.
                config_location = str(self._path(meta.get("local_assets", DEFAULT_ASSETS)))
                tokenizer_location = config_location
                config = AutoConfig.from_pretrained(config_location,local_files_only=True,trust_remote_code=False)
                if meta["num_labels"] != 3:
                    self.reason = "num_labels_mismatch";return
                config.num_labels = meta["num_labels"]
                if dict(config.id2label) != mapping:
                    self.reason="config_label_mapping_mismatch";return
                tokenizer = AutoTokenizer.from_pretrained(tokenizer_location,local_files_only=True,trust_remote_code=False)
                model = AutoModelForSequenceClassification.from_config(config,trust_remote_code=False)
                import inspect
                load_options={"weights_only":True} if "weights_only" in inspect.signature(torch.load).parameters else {}
                weights = torch.load(self._path(model_path),map_location="cpu",**load_options)
                if meta["state_dict_key"]: weights = weights[meta["state_dict_key"]]
                model.load_state_dict(weights,strict=True)
                if device == "cpu":torch.set_num_threads(max(1,min(int(os.getenv("SENTIMENT_CPU_THREADS","2")),8)))
                model.to(device);model.eval()
                digest = hashlib.sha256()
                with self._path(model_path).open('rb') as handle:
                    for chunk in iter(lambda:handle.read(1024*1024),b''): digest.update(chunk)
                self.checkpoint_sha256 = digest.hexdigest()
                digest.update(json.dumps(meta,sort_keys=True).encode())
                digest.update(b"phobert-local-batch-v2")
                digest.update(json.dumps({"mode":meta["preprocessing"],"clean_version":PREPROCESSING_VERSION,"segmentation":segment,"underthesea":package_version("underthesea") if segment else None},sort_keys=True).encode())
                digest.update(Path(__file__).with_name("preprocessing.py").read_bytes())
                for asset in sorted(self._path(meta.get("local_assets",DEFAULT_ASSETS)).iterdir()):
                    if asset.is_file() and asset.suffix in {".json",".txt",".codes"}:digest.update(asset.read_bytes())
                digest.update(config.to_json_string().encode())
                digest.update(json.dumps(tokenizer.get_vocab(),sort_keys=True).encode())
                self.version = digest.hexdigest()
                self.preprocessing_mode,self.word_segmentation=meta["preprocessing"],segment
                self.mapping,self.max_length,self.device = mapping,length,device
                self.tokenizer,self.model = tokenizer,model
                self.reason = None
                logger.info("Sentiment loaded device=%s version=%s",device,self.version[:12])
            except ImportError as exc:
                self.reason = "inference_dependency_missing"
                self.missing_dependency = getattr(exc,"name",None)
                logger.warning("Sentiment dependency missing module=%s",self.missing_dependency)
            except Exception as exc:
                self.reason = "model_or_metadata_invalid"
                logger.warning("Sentiment load failed type=%s",type(exc).__name__)
    def status(self,load=True):
        if load:self._load()
        return {"available":self.model is not None,"loaded":self.model is not None,"device":self.device,
                "labels":sorted(LABELS),"reason":self.reason,"model_version":self.version,"missing_dependency":self.missing_dependency,"checkpoint_sha256":self.checkpoint_sha256,"preprocessing":self.preprocessing_mode,"word_segmentation":self.word_segmentation,"cache_signature":getattr(self,"cache_signature",None)}
    def predict(self,text):
        return self.predict_batch([text], batch_size=1)[0]

    def predict_batch(self,texts,batch_size=None):
        texts=list(texts)
        if any(not isinstance(text,str) or not text.strip() for text in texts):
            raise ValueError("Nội dung không được để trống.")
        if not texts:return []
        self._load()
        if self.model is None:raise SentimentUnavailable(self.reason)
        import torch
        size=max(1,min(int(batch_size or os.getenv("SENTIMENT_BATCH_SIZE","2")),8))
        results=[None]*len(texts)
        prepared=[]
        for index,text in enumerate(texts):
            value=prepare_text(text,self.preprocessing_mode,self.word_segmentation)["tokenizer_text"]
            if not value:
                results[index]={"label":None,"classified":False,"reason":"empty_after_cleaning","positive_prob":None,"neutral_prob":None,"negative_prob":None,"confidence":None,"sentiment_score":None}
            else:prepared.append((index,value))
        with self._lock,torch.inference_mode():
            for offset in range(0,len(prepared),size):
                chunk=prepared[offset:offset+size]
                values=[x[1] for x in chunk]
                inputs=self.tokenizer(values,return_tensors="pt",truncation=True,padding=True,max_length=self.max_length)
                inputs={key:value.to(self.device) for key,value in inputs.items()}
                probabilities=torch.softmax(self.model(**inputs).logits,dim=-1).cpu().tolist()
                for (index,_),row in zip(chunk,probabilities):results[index]=self.normalize(row,self.mapping)
        return results

    @staticmethod
    def normalize(probabilities,mapping):
        import math
        if len(probabilities)!=3 or any(not math.isfinite(p) or p<0 or p>1 for p in probabilities) or abs(sum(probabilities)-1)>1e-4:
            raise ValueError("Invalid sentiment probabilities")
        values={mapping[i]:float(p) for i,p in enumerate(probabilities)}
        label=max(values,key=values.get)
        return {"label":label,**{k+"_prob":v for k,v in values.items()},"confidence":values[label],"sentiment_score":values["positive"]-values["negative"]}

@lru_cache(maxsize=1)
def _cached_predictor(signature):return SentimentPredictor()

def get_sentiment_predictor():
    # Reuse while settings/files are unchanged. A new model or preprocessing
    # setting creates a fresh loader and a new persistent sentiment cache key.
    settings=tuple(os.getenv(k,"") for k in ["SENTIMENT_MODEL_PATH","SENTIMENT_METADATA_PATH","SENTIMENT_DEVICE","SENTIMENT_MAX_LENGTH","SENTIMENT_WORD_SEGMENTATION"])
    paths=[Path(os.getenv("SENTIMENT_MODEL_PATH",DEFAULT_MODEL)),Path(os.getenv("SENTIMENT_METADATA_PATH",DEFAULT_METADATA)),Path(__file__).with_name("preprocessing.py"),Path(__file__)]
    assets=ROOT/DEFAULT_ASSETS
    paths.extend(p for p in assets.glob("*") if p.suffix in {".json",".txt",".codes"})
    signature=[]
    for path in paths:
        path=path if path.is_absolute() else ROOT/path
        try:stat=path.stat();signature.append((str(path),stat.st_size,stat.st_mtime_ns))
        except OSError:signature.append((str(path),None))
    cache_key=(settings,tuple(signature))
    predictor=_cached_predictor(cache_key)
    predictor.cache_signature=hashlib.sha256(json.dumps(cache_key,sort_keys=True).encode()).hexdigest()
    return predictor

