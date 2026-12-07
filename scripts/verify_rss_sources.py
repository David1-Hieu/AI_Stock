"""Audit configured, published RSS URLs once each; never enables a source."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')
import requests,feedparser
from services.rss_news_provider import source_config,now
parser=argparse.ArgumentParser();parser.add_argument('--output');args=parser.parse_args()
rows=[];seen=set()
for source in source_config():
 if not source['enabled']:
  rows.append({'source':source['label'],'enabled':False,'reason':source.get('terms_note')});continue
 for feed in source.get('feeds',[]):
  if feed['url'] in seen:continue
  seen.add(feed['url']);row={'source':source['label'],'url':feed['url'],'published_page':source['published_page'],'checked_at':now()}
  try:
   r=requests.get(feed['url'],timeout=(5,15),headers={'User-Agent':'AIStock/1.0 (local research RSS reader)'});f=feedparser.parse(r.content)
   row.update(http_status=r.status_code,content_type=r.headers.get('content-type'),rss_version=f.get('version'),entries=len(f.entries),valid=r.status_code==200 and bool(f.get('version')),fields=list(f.entries[0].keys()) if f.entries else [])
  except requests.RequestException as e:row.update(valid=False,error=type(e).__name__)
  rows.append(row)
text=json.dumps(rows,ensure_ascii=False,indent=2)
if args.output:Path(args.output).write_text(text,encoding='utf8')
print(text)
