import os,tempfile,unittest
from unittest.mock import patch,Mock
from ai.sentiment.predictor import SentimentUnavailable,SentimentPredictor
class ManualSentimentTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'STOCK_ANALYZE_DB':self.tmp.name+'/test.db'});self.env.start()
  from app import create_app
  self.client=create_app().test_client()
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def test_validation_does_not_load_model(self):
  with patch('routes.intelligence.get_sentiment_predictor') as loader:
   for body in [{},{'text':''},{'text':'   '},{'text':3},{'text':'a'*5001}]:
    self.assertEqual(self.client.post('/api/ai/sentiment/predict',json=body).status_code,400)
   loader.assert_not_called()
 def test_reuses_predictor_preserves_input_and_vietnamese_label(self):
  predictor=Mock();predictor.version='fixture';predictor.predict.return_value=SentimentPredictor.normalize([.1,.2,.7],{0:'negative',1:'neutral',2:'positive'})
  with patch('routes.intelligence.get_sentiment_predictor',return_value=predictor):
   response=self.client.post('/api/ai/sentiment/predict',json={'text':'  Tiêu đề tiếng Việt  '})
  self.assertEqual(response.status_code,200);self.assertEqual(response.get_json()['label_vi'],'Tích cực')
  predictor.predict.assert_called_once_with('  Tiêu đề tiếng Việt  ')
 def test_missing_model_safe(self):
  predictor=Mock();predictor.reason='model_not_found';predictor.predict.side_effect=SentimentUnavailable('SECRET_PATH')
  with patch('routes.intelligence.get_sentiment_predictor',return_value=predictor):
   r=self.client.post('/api/ai/sentiment/predict',json={'text':'tin'})
  self.assertEqual(r.status_code,503);self.assertNotIn('SECRET_PATH',r.get_data(as_text=True))

 def test_missing_dependency_message_is_actionable(self):
  predictor=Mock();predictor.reason='inference_dependency_missing';predictor.predict.side_effect=SentimentUnavailable('private path')
  with patch('routes.intelligence.get_sentiment_predictor',return_value=predictor):
   response=self.client.post('/api/ai/sentiment/predict',json={'text':'tin tài chính'})
  body=response.get_json();self.assertEqual(response.status_code,503);self.assertIn('torch',body['error']);self.assertNotIn('private path',body['error'])

if __name__=='__main__':unittest.main()
