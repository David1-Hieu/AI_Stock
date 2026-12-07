"""Opt-in live CafeF + real PhoBERT + browser smoke. Uses a temporary portfolio DB."""
import os,sys,json,tempfile,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')

def main():
    import torch
    torch.set_num_threads(2)
    os.environ['NEWS_PROVIDER']='cafef_rss'
    os.environ['SENTIMENT_DEVICE']='cpu'
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['STOCK_ANALYZE_DB']=str(Path(tmp)/'live.db')
        from app import create_app
        from database import upsert_holding
        from services.portfolio_news_service import PortfolioNewsService
        from ai.sentiment import get_sentiment_predictor
        from unittest.mock import patch
        app=create_app();upsert_holding('FPT',1,40)
        client=app.test_client()
        predictor=get_sentiment_predictor()
        with patch.object(predictor,'predict',wraps=predictor.predict) as inference:
            first=client.post('/api/news/refresh').get_json()
            assert first['available'] and first['sentiment_available'],first
            feed=client.get('/api/portfolio/news').get_json()
            assert feed['data'],'Live feed has no FPT article; cannot verify FPT today'
            calls=inference.call_count
            second=client.post('/api/news/refresh').get_json()
            assert second['analyzed']==0 and second['new_articles']==0 and inference.call_count==calls,second
        for article in feed['data']:
            assert article['symbol']=='FPT' and article['source']=='CafeF'
            assert abs(sum(article[k+'_prob'] for k in ['positive','neutral','negative'])-1)<1e-4
            assert article['url'].startswith('https://cafef.vn/')
        output=ROOT/'docs/verification';output.mkdir(parents=True,exist_ok=True)
        report={'first_refresh':first,'second_refresh':second,'inference_calls':calls,'articles':feed['data'],'alerts':client.get('/api/portfolio/news/alerts').get_json()['data']}
        if '--browser' in sys.argv:
            from playwright.sync_api import sync_playwright
            from werkzeug.serving import make_server
            server=make_server('127.0.0.1',0,app,threaded=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(channel='msedge',headless=True)
                    page=browser.new_page(viewport={'width':1440,'height':1100})
                    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                    page.route('**/api/agent/status',lambda route:route.fulfill(json={'online':False}))
                    page.goto(f'http://127.0.0.1:{server.server_port}/portfolio')
                    page.locator('#portfolioNews .news-card').first.wait_for()
                    links=page.locator('#portfolioNews a')
                    assert links.count()==len(feed['data'])
                    link=links.first
                    assert link.get_attribute('href')==feed['data'][0]['url']
                    assert link.get_attribute('target')=='_blank'
                    assert link.get_attribute('rel')=='noopener noreferrer'
                    with page.expect_popup() as popup_info:link.click()
                    popup=popup_info.value
                    try:
                        popup.wait_for_load_state('domcontentloaded',timeout=30000)
                        report['original_opened']=popup.url
                    except Exception:
                        report['original_opened']=popup.url
                        report['original_load']='navigation timed out'
                    assert 'cafef.vn/' in popup.url
                    popup.close()
                    page.locator('#newsMonitor').scroll_into_view_if_needed()
                    page.locator('#newsMonitor').screenshot(path=str(output/'cafef-live-portfolio.png'))
                    page.locator('#refreshPortfolioNews').click()
                    page.wait_for_function("!document.querySelector('#refreshPortfolioNews').disabled",timeout=60000)
                    assert not errors,errors
                    report['browser']='PASS: real news cards, original link popup, refresh button, no JS errors'
                    browser.close()
            finally:server.shutdown();thread.join(timeout=5)
        (output/'cafef-live-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k not in {'articles','alerts'}}))
        print('Stored articles:',len(feed['data']),'Alerts:',len(report['alerts']))
if __name__=='__main__':main()
