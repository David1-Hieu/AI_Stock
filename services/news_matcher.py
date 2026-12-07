import re
import unicodedata

# Explicit company aliases, not sentiment labels or simulated market/news data.
ALIASES={"HPG":["Hòa Phát","Tập đoàn Hòa Phát","Thép Hòa Phát"],"PVD":["PV Drilling","Tổng công ty cổ phần Khoan và Dịch vụ Khoan Dầu khí"],"FPT":["Tập đoàn FPT","FPT Corporation"],"MBB":["Ngân hàng Quân đội","MB Bank"]}
def normalized(text):
    text=unicodedata.normalize("NFD",str(text).casefold().replace("đ","d"))
    return re.sub(r"\s+"," ","".join(c for c in text if unicodedata.category(c)!="Mn"))

class StockNewsMatcher:
    def __init__(self,aliases=None):
        self.exclusions={}
        if aliases is not None:
            self.aliases=aliases
            return
        import json
        from pathlib import Path
        path=Path(__file__).resolve().parents[1]/'config/news_company_aliases.json'
        self.aliases={k:list(v['aliases']) for k,v in json.loads(path.read_text(encoding='utf8')).items()} if path.is_file() else dict(ALIASES)
        if path.is_file():self.exclusions={k:v.get('exclude_phrases',[]) for k,v in json.loads(path.read_text(encoding='utf8')).items()}
        # Consume already-cached company information only: news never triggers FHSC.
        try:
            from services.reference_service import get_equity_listing
            if get_equity_listing.cache_info().currsize:
                frame=get_equity_listing()
                for _,row in frame.iterrows():
                    symbol=str(row.get('symbol','')).upper()
                    if not re.fullmatch('[A-Z]{3}',symbol):continue
                    for key in ['organ_name','company_name','short_name']:
                        name=row.get(key)
                        if isinstance(name,str) and len(name.strip())>=8 and normalized(name) not in {'ngan hang','cong ty','tap doan','chung khoan','co phieu'}:self.aliases.setdefault(symbol,[]).append(name.strip())
        except Exception:
            pass
    def match(self,article,symbols):
        text=normalized(" ".join(str(article.get(k) or "") for k in ("title","summary","content")))
        explicit=str(article.get("symbol") or "").upper()
        matches=[]
        for symbol in symbols:
            relevant=text
            for phrase in self.exclusions.get(symbol,[]):relevant=re.sub(r"(?<!\w)"+re.escape(normalized(phrase))+r"(?!\w)"," ",relevant)
            if symbol==explicit or any(re.search(r"(?<!\w)"+re.escape(normalized(term))+r"(?!\w)",relevant) for term in [symbol,*self.aliases.get(symbol,[])]): matches.append(symbol)
        return matches
