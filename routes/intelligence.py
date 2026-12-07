from flask import Blueprint, jsonify, request
from ai.sentiment import get_sentiment_predictor
from services.portfolio_news_service import PortfolioNewsService
from database import news as db
import re
intelligence_bp=Blueprint('intelligence',__name__)

@intelligence_bp.get('/api/ai/sentiment/status')
def sentiment_status():return jsonify(get_sentiment_predictor().status())

@intelligence_bp.post('/api/ai/sentiment/predict')
def predict_sentiment():
    from ai.sentiment.predictor import SentimentUnavailable
    body=request.get_json(silent=True)
    text=body.get('text') if isinstance(body,dict) else None
    if not isinstance(text,str) or not text.strip():
        return jsonify(error='Vui lòng nhập tiêu đề hoặc đoạn tin tiếng Việt.',reason='empty_text'),400
    if len(text)>5000:
        return jsonify(error='Nội dung tối đa 5.000 ký tự.',reason='text_too_long'),400
    predictor=get_sentiment_predictor()
    try:
        result=predictor.predict(text)
        return jsonify(success=True,**result,label_vi={'positive':'Tích cực','neutral':'Trung tính','negative':'Tiêu cực'}.get(result['label'],'Chưa phân loại'),model_version=predictor.version,input_truncation_tokens=256)
    except SentimentUnavailable:
        messages={'inference_dependency_missing':'Môi trường Python chạy backend thiếu thư viện suy luận. Cài torch và transformers theo requirements.txt vào đúng môi trường rồi khởi động lại backend.','model_not_found':'Không tìm thấy trọng số PhoBERT. Kiểm tra SENTIMENT_MODEL_PATH trên backend.','training_metadata_missing':'Không tìm thấy metadata huấn luyện. Kiểm tra SENTIMENT_METADATA_PATH trên backend.'}
        return jsonify(error=messages.get(predictor.reason,'Mô hình cảm xúc chưa sẵn sàng. Kiểm tra trọng số, metadata và tokenizer trên backend.'),reason=predictor.reason),503
    except Exception:
        return jsonify(error='Không phân tích được tin. Vui lòng thử lại.',reason='sentiment_inference_failed'),503

@intelligence_bp.get('/api/news/<symbol>')
def symbol_news(symbol):
    symbol=symbol.upper().strip()
    if not re.fullmatch('[A-Z]{3}',symbol):return jsonify(error='Mã không hợp lệ'),400
    return jsonify(PortfolioNewsService().feed(symbol))

@intelligence_bp.get('/api/portfolio/news')
def portfolio_news():return jsonify(PortfolioNewsService().feed())

@intelligence_bp.post('/api/news/refresh')
@intelligence_bp.post('/api/portfolio/news/refresh')
def refresh_news():return jsonify(PortfolioNewsService().refresh())

@intelligence_bp.get('/api/portfolio/news/alerts')
def portfolio_alerts():
    service=PortfolioNewsService()
    return jsonify(**service.provider.status(),data=service.feed()["alerts"])

@intelligence_bp.post('/api/news/alerts/<int:alert_id>/read')
def read_alert(alert_id):
    ok=db.mark_read(alert_id)
    return jsonify(success=ok),200 if ok else 404

@intelligence_bp.get('/api/portfolio/risk')
def portfolio_risk():
    from services.quant_analytics_service import risk_summary
    from services.market_data_service import get_market_data_service
    data=[]
    for symbol in PortfolioNewsService().symbols()[:15]:
        try:
            frame=get_market_data_service().get_ohlcv(symbol,days=252)
            result=risk_summary(frame.set_index('date')['close'])
        except Exception:result={"available":False,"reason":"market_data_unavailable"}
        data.append({"symbol":symbol,**result})
    return jsonify(success=True,data=data,scope='individual_positions_not_portfolio_aggregate')
