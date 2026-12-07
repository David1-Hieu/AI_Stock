"""Shared verified trading calendar for ingestion, rolling windows and scheduler."""
import json,os
from pathlib import Path
from datetime import date

def trading_day(day,calendar):
 if day.weekday()>4:return False
 if not calendar or not calendar.get('source') or not (calendar.get('valid_from','9999')<=day.isoformat()<=calendar.get('valid_to','0000')):return None
 return day.isoformat() not in calendar.get('holidays',[])

def read_calendar():
 path=os.getenv('EOD_CALENDAR_FILE','config/trading_calendar.json')
 try:
  value=json.loads(Path(path).read_text(encoding='utf8'))
  if not isinstance(value,dict):return {}
  if date.fromisoformat(value['valid_from'])>date.fromisoformat(value['valid_to']):return {}
  for day in value.get('holidays',[]):date.fromisoformat(day)
  return value
 except (OSError,ValueError,TypeError,KeyError):return {}

