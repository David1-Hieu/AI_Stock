import unittest,os,tempfile
from unittest.mock import patch,Mock
from pathlib import Path
from ai.sentiment.preprocessing import clean_text,prepare_text
from ai.sentiment.predictor import get_sentiment_predictor,segmentation_enabled

class PreprocessingTests(unittest.TestCase):
 def test_notebook_clean_order(self):
  self.assertEqual(clean_text('  &lt;b&gt;HPG&lt;/b&gt; lợi_nhuận!!! \u200bA\x01B https://example.com a@b.vn '),'HPG lợi nhuận! A B url email')
  self.assertEqual(clean_text('Không giảm 5% tại thị_trường!!!'),'Không giảm 5% tại thị trường!')
 def test_unicode_and_empty(self):
  self.assertEqual(clean_text('Ho\u0300a Pha\u0301t'),'Hòa Phát');self.assertEqual(clean_text('<br>\u200b\x00 _'),'');self.assertEqual(clean_text(None),'')
 def test_segmentation_preserves_generated_underscores(self):
  import sys
  fake=Mock();fake.word_tokenize.return_value='lợi_nhuận tăng_trưởng'
  with patch.dict(sys.modules,{'underthesea':fake}):
   r=prepare_text('lợi_nhuận tăng_trưởng',segment=True)
  fake.word_tokenize.assert_called_once_with('lợi nhuận tăng trưởng',format='text')
  self.assertEqual(r['tokenizer_text'],'lợi_nhuận tăng_trưởng')
 def test_pipeline_switch_changes_singleton(self):
  with patch.dict(os.environ,{'SENTIMENT_WORD_SEGMENTATION':'false'}):
   a=get_sentiment_predictor();self.assertIs(a,get_sentiment_predictor())
  with patch.dict(os.environ,{'SENTIMENT_WORD_SEGMENTATION':'true'}):self.assertIsNot(a,get_sentiment_predictor())
 def test_file_change_changes_singleton(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'model.pth';p.write_bytes(b'a')
   with patch.dict(os.environ,{'SENTIMENT_MODEL_PATH':str(p)}):
    a=get_sentiment_predictor();p.write_bytes(b'changed');self.assertIsNot(a,get_sentiment_predictor())
 def test_empty_clean_input_never_calls_tokenizer(self):
  from ai.sentiment.predictor import SentimentPredictor
  p=SentimentPredictor();p._attempted=True;p.model=Mock();p.tokenizer=Mock();p.preprocessing_mode='clean_text_v1'
  result=p.predict('<br> _');self.assertIsNone(result['label']);self.assertFalse(result['classified']);p.tokenizer.assert_not_called()
