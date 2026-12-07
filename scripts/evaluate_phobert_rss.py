"""Evaluate the frozen deployed PhoBERT only after human RSS labels are complete."""
import argparse,csv,hashlib,json,sys,unicodedata,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST=ROOT/'docs/verification/system-audit/config-selection-20261206/final-rss-holdout/evaluation-manifest.json'
LABELS={'Tiêu cực':0,'Trung tính':1,'Tích cực':2}
ENGLISH={0:'negative',1:'neutral',2:'positive'}
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}

def read_annotation(path):
    """Read the named sheet and text labels; do not execute workbook formulas."""
    with zipfile.ZipFile(path) as z:
        wb=ET.fromstring(z.read('xl/workbook.xml'));sheet=next((s for s in wb.find('m:sheets',NS) if s.get('name')=='Gán nhãn'),None)
        if sheet is None:raise ValueError('Không có sheet Gán nhãn.')
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'));targets={r.get('Id'):r.get('Target') for r in rels};target=targets[sheet.get('{'+NS['r']+'}id')];part=target.lstrip('/') if target.startswith('/') else 'xl/'+target
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():strings=[''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',NS)]
        xml=ET.fromstring(z.read(part));headers=None;result=[]
        for row in xml.findall('m:sheetData/m:row',NS):
            cells={}
            for c in row.findall('m:c',NS):
                if c.find('m:f',NS) is not None:raise ValueError('Không dùng công thức trong sheet gán nhãn.')
                addr=c.get('r');col=''.join(x for x in addr if x.isalpha());v=c.find('m:v',NS);value=v.text if v is not None and v.text else ''
                if c.get('t')=='s':value=strings[int(value)]
                elif c.get('t')=='inlineStr':value=''.join(c.find('m:is',NS).itertext())
                cells[col]=value
            if headers is None:
                if 'ID' in cells.values() and 'Nhãn người gán' in cells.values():headers={v:k for k,v in cells.items() if v}
                continue
            if not any(cells.values()):continue
            result.append({'row':int(row.get('r')),'id':cells.get(headers['ID'],''),'title':cells.get(headers['Tiêu đề'],''),'source':cells.get(headers['Nguồn'],''),'url':cells.get(headers['URL'],''),'label':cells.get(headers['Nhãn người gán'],''),'notes':cells.get(headers['Ghi chú'],'')})
        if headers is None:raise ValueError('Thiếu hàng tiêu đề đúng định dạng.')
        return result

def normalize(s):return unicodedata.normalize('NFC',str(s)).strip()

def validate_rows(rows,manifest):
    expected={r['id']:r for r in manifest['items']};seen=set();errors=[];validated=[]
    for r in rows:
        key=normalize(r['id']);prefix=f"Dòng {r.get('row','?')}, ID {key or '(trống)'}"
        if not key:errors.append(prefix+': thiếu ID');continue
        if key in seen:errors.append(prefix+': ID trùng');continue
        seen.add(key)
        if key not in expected:errors.append(prefix+': ID không thuộc tập đã khóa');continue
        src=expected[key]
        for f in ['title','source','url']:
            if normalize(r.get(f,''))!=normalize(src[f]):errors.append(prefix+f': {f} đã thay đổi so với bản gốc')
        label=normalize(r.get('label',''))
        if label not in LABELS:errors.append(prefix+(': nhãn trống' if not label else ': nhãn không hợp lệ'))
        notes=normalize(r.get('notes','')).casefold()
        if notes.startswith(('rà lại','cần rà lại','chưa chốt')):errors.append(prefix+': còn ghi chú chờ rà lại/chưa chốt')
        if label in LABELS:validated.append(dict(src,gold=LABELS[label],human_notes=r.get('notes','')))
    for key in sorted(set(expected)-seen):errors.append('Thiếu ID đã khóa: '+key)
    if errors:raise ValueError('\n'.join(errors))
    return validated

def summarize(gold,pred):
    from sklearn.metrics import classification_report,confusion_matrix,f1_score
    names=list(LABELS);return {'n':len(gold),'class_counts':{name:gold.count(i) for name,i in LABELS.items()},'macro_f1':float(f1_score(gold,pred,labels=[0,1,2],average='macro',zero_division=0)),'per_class':classification_report(gold,pred,labels=[0,1,2],target_names=names,output_dict=True,zero_division=0),'confusion_matrix_labels':names,'confusion_matrix_rows':'gold','confusion_matrix_columns':'prediction','confusion_matrix':confusion_matrix(gold,pred,labels=[0,1,2]).tolist()}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input',type=Path,required=True);parser.add_argument('--manifest',type=Path,default=DEFAULT_MANIFEST);parser.add_argument('--output',type=Path,default=ROOT/'outputs/rss-holdout-20261206/evaluation');parser.add_argument('--validate-only',action='store_true');args=parser.parse_args()
    try:
        manifest=json.loads(args.manifest.read_text(encoding='utf-8'));rows=validate_rows(read_annotation(args.input),manifest)
    except (ValueError,KeyError,zipfile.BadZipFile,OSError,ET.ParseError) as exc:
        print('Chưa thể đánh giá; chưa gọi predictor:\n'+str(exc),file=sys.stderr);return 2
    if args.validate_only:print(f'Hợp lệ: {len(rows)} mẫu. Chưa chạy predictor hoặc tính chất lượng.');return 0
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from importlib.metadata import version
    sys.path.insert(0,str(ROOT));from ai.sentiment.predictor import get_sentiment_predictor
    for name,expected in manifest['frozen_file_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:raise RuntimeError('Cấu hình/code/tokenizer thay đổi so với bản khóa: '+name)
    for name,expected_version in manifest.get('environment_versions',{}).items():
        if version(name)!=expected_version:raise RuntimeError('Môi trường khác bản triển khai đã khóa: '+name+' cần '+expected_version)
    if version('underthesea')!=manifest['runtime']['underthesea']:raise RuntimeError('Phiên bản Underthesea khác bản đang triển khai đã khóa.')
    predictor=get_sentiment_predictor();status=predictor.status();expected=manifest['runtime']['status']
    if not status.get('available') or any(status.get(k)!=expected[k] for k in ['checkpoint_sha256','model_version','word_segmentation','preprocessing']):raise RuntimeError('Predictor không khớp checkpoint/cấu hình triển khai đã khóa.')
    if predictor.max_length!=256:raise RuntimeError('Giới hạn token không đúng bản khóa.')
    values=predictor.predict_batch([r['title'] for r in rows],batch_size=8);reverse={v:k for k,v in ENGLISH.items()}
    if any(x.get('label') not in reverse for x in values):raise RuntimeError('Có mẫu chưa phân loại; không bỏ mẫu hoặc gán neutral.')
    pred=[reverse[v['label']] for v in values];gold=[r['gold'] for r in rows];metrics=summarize(gold,pred);metrics.update(checkpoint_sha256=status['checkpoint_sha256'],pipeline_version=status['model_version'],input_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),screening_limitations=manifest['screening_limitations'],dataset_role='RSS human-labeled final evaluation, not deployment configuration selection',validation_selection_macro_f1=0.9795857259137568)
    args.output.mkdir(parents=True,exist_ok=True);(args.output/'metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf-8')
    names=list(LABELS)
    with (args.output/'confusion_matrix.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['Thực tế / Dự đoán',*names]);writer.writerows([[name,*row] for name,row in zip(names,metrics['confusion_matrix'])])
    for filename,wrong_only in [('predictions.csv',False),('errors.csv',True)]:
        with (args.output/filename).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(['ID','Tiêu đề','Nhãn người gán','Nhãn dự đoán','Nguồn','Ngày đăng','URL'])
            for r,p in zip(rows,pred):
                if not wrong_only or p!=r['gold']:writer.writerow([r['id'],r['title'],names[r['gold']],names[p],r['source'],r['published_at'],r['url']])
    print(json.dumps({'n':len(rows),'class_counts':metrics['class_counts'],'macro_f1':metrics['macro_f1'],'output':str(args.output)},ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
