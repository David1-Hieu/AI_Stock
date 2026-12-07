"""Real weights, notebook-equivalent tokenization vs HTTP web. Not a held-out evaluation."""
import os,sys,json,tempfile,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
import torch
torch.set_num_threads(2)
from transformers import AutoConfig,AutoTokenizer,AutoModelForSequenceClassification
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
samples=['Doanh nghiệp bị xử phạt do vi phạm công bố thông tin','Thông báo lịch họp đại hội cổ đông','Lợi nhuận doanh nghiệp tăng trưởng mạnh']
assets=ROOT/'ai/sentiment/assets/phobert-base'
config=AutoConfig.from_pretrained(assets,local_files_only=True);config.num_labels=3
reference=AutoModelForSequenceClassification.from_config(config)
reference.load_state_dict(torch.load(ROOT/os.environ['SENTIMENT_MODEL_PATH'],map_location='cpu',weights_only=True),strict=True);reference.eval()
tokenizer=AutoTokenizer.from_pretrained(assets,local_files_only=True)
# Notebook tokenizer_function: raw title, truncation=True, padding=True, max_length=256.
inputs=tokenizer(samples,truncation=True,padding=True,max_length=256,return_tensors='pt')
with torch.no_grad():probs=reference(**inputs).logits.softmax(-1).tolist()
del reference
mapping={0:'negative',1:'neutral',2:'positive'}
with tempfile.TemporaryDirectory() as tmp:
 os.environ['STOCK_ANALYZE_DB']=tmp+'/test.db'
 from app import create_app
 app=create_app();client=app.test_client();results=[]
 for text,expected in zip(samples,probs):
  response=client.post('/api/ai/sentiment/predict',json={'text':text});assert response.status_code==200,response.get_json()
  data=response.get_json();label=mapping[max(range(3),key=lambda i:expected[i])]
  assert data['label']==label
  delta=max(abs(data[mapping[i]+'_prob']-expected[i]) for i in range(3));assert delta<1e-4,delta
  results.append({'text':text,'dataset_origin':'supplemental smoke input; original final_dataset.csv absent','ground_truth':None,'reference_prediction':label,'web_prediction':data['label'],'max_probability_delta':delta,'label_vi':data['label_vi']})
 assert client.post('/api/ai/sentiment/predict',json={'text':'   '}).status_code==400
 server=make_server('127.0.0.1',0,app,threaded=True);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='msedge',headless=True);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/analysis')
   for record in results:
    page.locator('#sentimentText').fill(record['text']);page.locator('#sentimentSubmit').click()
    page.wait_for_function("document.querySelector('#sentimentStatus').textContent==='Đã phân tích xong.'")
    assert page.locator('#sentimentResult strong').inner_text()==record['label_vi']
   page.locator('#manualSentiment').screenshot(path=str(ROOT/'docs/verification/manual-sentiment.png'))
   assert not errors,errors
   browser.close()
 finally:server.shutdown();thread.join(timeout=5)
 (ROOT/'docs/verification/manual-sentiment-parity.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
 print('PASS: notebook-equivalent raw inference, web API and real browser labels agree',json.dumps(results))
