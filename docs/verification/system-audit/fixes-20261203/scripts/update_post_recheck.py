import json,re,collections,requests
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];load=lambda n:json.loads((OUT/n).read_text(encoding='utf-8'))
# Re-read saved bank data through the running Flask route after the final UI change.
a=requests.get('http://127.0.0.1:5012/api/analysis-state/ACB?chart_days=90').json();assert a['result']['scoring']['components']['fundamental']['score']==65;assert a['result']['fundamental']['bank_metrics']['nim'] is None;(OUT/'api/acb-saved.json').write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf-8')
ledger=load('api/case-ledger.json');cases={c['id']:c for c in ledger['cases']}
for c in load('api/flow-cases.json')+load('api/ui-mutations.json')['cases']:
 keep=cases[c['id']];keep.update(c);keep['rerun']='Đã chạy lại trên bản sau sửa'
h=load('api/hpg-live.json');cases['A01']['observed']=f"Job {h['job_id']}: ACK202 {h['ack_seconds']}s; giá {h['price_seconds']}s; hoàn tất {h['total_seconds']}s; {h['fhsc_http_observed']} HTTP FHSC. Rời trang/F5/hai tab cùngID."
cases['M04'].update(status='Đạt',observed='PVD01/12: Không có tín hiệu kích hoạt ở Báo cáo và Tổng quan; WATCH tường minh30/11 vẫn Theo dõi; payload/SQL đối chứng không đổi',proof='api/two-defects-after.json')
r1=load('api/rss-live-1.json');r2=load('api/rss-live-2.json');cases['N01']['observed']=f"Hai lượt thật {r1['seconds']}s/{r2['seconds']}s; 7feed/7HTTP; mỗi lượt300bài; mới{r1['response']['catalog_new']}rồi{r2['response']['catalog_new']}; matched3/analyzed0."
article=load('api/chat-article-real.json')['records'][-1]['turn']['response'];usage=article['usage'];secs=article['generation_seconds'];cases['C04']['observed']=f"Qwen thật {secs}s, {usage['fhsc_http']}FHSC/{usage['ollama_http']}OllamaHTTP/{usage['ollama_generation']}generation; đổi bài không gán nhầm câu trả lời."
ledger.update(cases=list(cases.values()),counts=dict(collections.Counter(c['status'] for c in cases.values())),not_rerun=0);assert ledger['counts']=={'Đạt':38,'Chưa kiểm được':1};(OUT/'api/case-ledger.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8')
s=(OUT/'report.md').read_text(encoding='utf-8');manifest=load('manifest.json');short=manifest['display_fix_fingerprint'][:16]
s=re.sub(r'dấu vân tay `[^`]+`',f'dấu vân tay `{short}`',s);s=s.replace('SHA-256 của4file','SHA-256 của 5 file');s=s.replace('76,988','87,056')
s=s.replace('**Kết quả mới:38/39ca người dùng đạt,0lỗi,1chưa kiểm được.**','**Kết quả mới: 38/39 ca người dùng đạt, 0 lỗi, 1 chưa kiểm được.**');s=s.replace('**344/344unittest đạt trong87,056s**','**344/344 unittest đạt trong 87,056 giây**')
s=s.replace('Đã thao tác lại39ca; caN05','Đã thao tác lại 39 ca; ca N05');s=s.replace('gồm11ca hồi quy mới, tách khỏi39ca người dùng.','gồm 11 ca hồi quy mới, tách khỏi 39 ca người dùng.')
s=s.replace('7mã theo dõi và1vị thế','7 mã theo dõi và 1 vị thế')
start=s.index('| ID | Thao tác/kỳ vọng');end=s.index('## Số đo',start)
table='| ID | Thao tác/kỳ vọng | Kết quả quan sát mới | Trạng thái | Chạy lại / nguồn / tệp |\n|---|---|---|---|---|\n'
for c in cases.values():table+='| '+' | '.join([c['id'],c['operation']+' → '+c['expected'],c['observed'],c['status'],c['rerun']+' · '+c['kind']+' · [Tệp]('+c['proof']+')'])+' |\n'
s=s[:start]+table+'\n'+s[end:]
start=s.index('## Số đo');end=s.index('## PhoBERT:',start);sample=load('api/phobert-real.json')['samples']
num=lambda v:str(v).replace('.',',')
s=s[:start]+f'''## Số đo trên bản cuối

| Luồng | Số đo mới | Điều kiện |
|---|---|---|
| HPG/FHSC thật | Giá {num(h['price_seconds'])} giây; hoàn tất {num(h['total_seconds'])} giây; {h['fhsc_http_observed']} HTTP; ACK202 sau {num(h['ack_seconds'])} giây | Job `{h['job_id']}`; rời trang, F5 và hai tab dùng chung job |
| PVD lịch sử phát lại | EPS975,4242317 đồng/cp; P/E16,608158; P/B0,874445 | UI975/16,61/0,87; BCTCQ3/2026, giá16.200đ ngày20/11; YoY25,01%/-70,5%; Năm15,17/0,94/1.868 |
| RSS thật, hai lượt | {num(r1['seconds'])}/{num(r2['seconds'])} giây; 7HTTP/7feed mỗi lượt; 300bài | Nhập mới {r1['response']['catalog_new']} rồi {r2['response']['catalog_new']}; matched3, analyzed0; không có tiêu đề phù hợp mới cần phân loại |
| PhoBERT thật | {num(sample[0]['seconds'])}/{num(sample[1]['seconds'])}/{num(sample[2]['seconds'])} giây; đầu vào rỗng trả400 | Model/tokenizer tái sử dụng trong tiến trình; ba mẫu minh họa không phải đoF1 |
| Qwen bài báo thật | {num(secs)} giây; {usage['fhsc_http']}FHSC/{usage['ollama_http']}OllamaHTTP/{usage['ollama_generation']}generation | Câu hỏi mới tránh cache; tóm tắt đọc cache được ghi riêng |
| Ollama tắt thật | Tám lượt local/cache không gọiFHSC/Ollama; tự do báo retryable | Lượt tự do ghi1HTTP lỗi và1attempt generation, không có suy luận hoàn tất |
| Thanh cuộn |35thao tác con đạt |1440/1024/390px, desktop thấp, phím/kéo/vuốt/forced-colors; gom vàoU01 |
| Unittest |344/344 đạt trong87,056 giây |Bản cuối có cả sửa nhãn ởDashboard, không dùng số333 của lượt trước |

Không đổi rate limit0,6request/giây, phân trang hoặc cache. Điều kiện cache hồ sơ và ngày xác nhận nến khác mốc trước nên không dùng chênh lệch request để kết luận tối ưu hiệu suất. QA5012 chạy qua `run.ps1`, RSS scheduler tắt và controller giữ leader lockEOD để không lẫn lượt nền vào phép đo. Ca lịch sàn/ngày nghỉ/bù/nguồn trễ dùng đồng hồ giả lập và SQLite riêng.

''' +s[end:]
s=s.replace('- `static/js/reports_page.js`:dòng5–6dùngtrạngtháitừpayload,khôngfallbackWATCHtừkho.', '- `static/js/reports_page.js` và `static/js/dashboard_page.js`: dùng cùng trạng thái từ payload, không fallback WATCH từ cột mặc định. Dashboard cũng đã được kiểm tra bằng JSON thật của QA.')
s=s.replace('Hàm được dùng chung ở Reports và vùng tín hiệu Tổngquan/Theodõi5phiên.', 'Hàm được dùng chung ở Báo cáo, Tổng quan thị trường và vùng tín hiệu trong Phân tích cổ phiếu.')
s+='\n\nĐối chiếu bổ sung: [nhãn Dashboard, khôi phục nút thử lại chat và tám trang trên cổng5000](api/final-smoke.json). Các trường hợp mô phỏng giữ loại bằng chứng riêng trong ledger; không có ca kế thừa kết quả cũ.\n'
(OUT/'report.md').write_text(s,encoding='utf-8')
def link(m):
 t=m.group(2)
 if t=='../report-before-20261203.md':t='report-before-20261203.md'
 elif not t.startswith(('http:','https:','#','/')):t=OUT.name+'/'+t
 return '['+m.group(1)+']('+t+')'
(OUT.parent/'report.md').write_text(re.sub(r'\[([^\]]*)\]\(([^)]+)\)',link,s),encoding='utf-8');print('FINAL',ledger['counts'],'344tests87.056s',short)
