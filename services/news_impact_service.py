from datetime import datetime, timezone
import math

def parse_time(value):
    parsed=datetime.fromisoformat(str(value).replace("Z","+00:00"))
    if parsed.tzinfo is None: raise ValueError("Publication time must include timezone")
    return parsed.astimezone(timezone.utc)

class NewsImpactService:
    def score(self,sentiment,published_at,now=None):
        now=now or datetime.now(timezone.utc)
        age=(now-parse_time(published_at)).total_seconds()/3600
        if age < -0.1: raise ValueError("Publication time is in the future")
        strength=abs(float(sentiment["sentiment_score"]))
        confidence=float(sentiment["confidence"])
        if not all(math.isfinite(v) and 0<=v<=1 for v in [strength,confidence]): raise ValueError("Invalid sentiment")
        # Explicit MVP policy: exponential decay with a 24-hour half-life.
        score=round(strength*confidence*(0.5**(max(age,0)/24))*100,2)
        severity="CRITICAL" if score>=85 else "HIGH" if score>=70 else "MEDIUM" if score>=40 else "LOW"
        return {"impact_score":score,"severity":severity,"impact_kind":"news_emotional_impact"}
