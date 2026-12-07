from pathlib import Path
root=Path.cwd();p=root/'static/js/common.js'
s=p.read_text(encoding='utf-8');s+='''

// Presentation only: never infer a rule action from the storage default WATCH.
Object.assign(StockApp, {
 signalInfo(record={}) {
  const p=record.payload && typeof record.payload==='object'?record.payload:record;
  const explicit=p.system_action||p.action;
  const status=p.signal_status||record.signal_status;
  const none={status:'no_trigger',action:null,label:'Không có tín hiệu kích hoạt',reason:'Bộ quy tắc đã chạy, không có điều kiện kích hoạt.'};
  if(status==='no_trigger')return none;
  if(status==='failed'||status==='error'||(p.success===false&&p.error))return {status:'failed',action:null,label:'Sinh tín hiệu gặp lỗi',reason:p.error||'Lần chạy bộ quy tắc gặp lỗi.'};
  if(status==='incomplete'||(p.success===false))return {status:'incomplete',action:null,label:'Chưa đủ dữ liệu sinh tín hiệu',reason:'Bộ quy tắc chưa hoàn tất với dữ liệu hợp lệ.'};
  if(status==='not_run'||status==='analysis_required')return {status:'not_run',action:null,label:'Chưa chạy bộ quy tắc',reason:'Chưa có kết quả bộ quy tắc cho phiên này.'};
  if(explicit&&(p.success===true||status==='complete'))return {status:'complete',action:explicit,label:(this.actionInfo?.(explicit)||[explicit])[0],reason:null};
  if(p.success===true&&Array.isArray(p.signals)&&p.signals.length===0)return none;
  return {status:'unknown',action:null,label:'Chưa xác minh trạng thái tín hiệu',reason:'Bản ghi thiếu trạng thái hoàn tất hoặc hành động của bộ quy tắc.'};
 },
 fundamentalAssessment(f={},scoring={}) {
  const current=Object.prototype.hasOwnProperty.call(scoring.components||{},'fundamental');
  const component=current?(scoring.components.fundamental||{}):(f.score||{});
  const raw=component.score;
  const score=raw===null||raw===undefined||raw===''||component.available===false?null:(Number.isFinite(Number(raw))?Number(raw):null);
  const source=current?'scoring.components.fundamental':'fundamental.score (bộ điểm cũ)';
  if(score===null)return {score:null,source,summary:'Chưa đủ dữ liệu để đánh giá điểm cơ bản.'};
  if(!current)return {score,source,summary:(component.summary_vi||`Điểm cơ bản ${this.num(score,1)}/100.`)+' Nguồn: bộ điểm cũ của bản đã lưu.'};
  const details=[...(component.reasons||[]),...(component.warnings||[])].filter((v,i,a)=>v&&a.indexOf(v)===i);
  const partial=f.bank_metrics?.partial_assessment?' Đánh giá một phần — còn thiếu chỉ tiêu ngân hàng.':'';
  return {score,source,summary:`Điểm cơ bản ${this.num(score,1)}/100.${partial}`+(details.length?' '+details.join('; ')+'.':'')};
 }
});
''';p.write_text(s,encoding='utf-8')
p=root/'static/js/reports_page.js';s=p.read_text(encoding='utf-8');s=s.replace("const p=x.payload||{},reason=(p.risks||[])[0]||(p.signals||[])[0]||'Chưa có diễn giải bổ sung.';", "const p=x.payload||{},signal=A.signalInfo(x),reason=signal.reason||(p.risks||[])[0]||(p.signals||[])[0]||'Chưa có diễn giải bổ sung.';");s=s.replace('${A.badge(p.system_action||x.action)}','${signal.action?A.badge(signal.action):E(signal.label)}');p.write_text(s,encoding='utf-8')
p=root/'static/js/analysis_page.js';s=p.read_text(encoding='utf-8');s=s.replace('function renderOverview(t,f,row,monitor){','function renderOverview(t,f,row,monitor,scoring={}){');s=s.replace('    const score=f.score||{};\n    const finalScore=', '    const assessment=StockApp.fundamentalAssessment(f,scoring);\n    const finalScore=');s=s.replace("(score.summary_vi||'Chưa có đánh giá cơ bản.')",'assessment.summary');s=s.replace('const monitorData=(monitor&&monitor.success)?monitor:null;','const monitorData=(monitor&&monitor.success)?monitor:null;\n    const monitorSignal=StockApp.signalInfo(monitor||{});');s=s.replace("${monitorData.system_action?pill(monitorData.system_action,'warn'):'Chưa ghi nhận'}", "${monitorSignal.action?pill(monitorSignal.label,'warn'):esc(monitorSignal.label)}");s=s.replace('    const missing=m.missing||{};','    const missing=m.missing||{};\n    const signal=StockApp.signalInfo(m);');s=s.replace("m.signal_status==='no_trigger'?'Không có tín hiệu kích hoạt':m.signal_status==='incomplete'?'Chưa đủ dữ liệu sinh tín hiệu':m.system_action?pill((StockApp.actionInfo?.(m.system_action)||[m.system_action])[0],'warn'):'Chưa chạy bộ quy tắc'", "signal.action?pill(signal.label,'warn'):esc(signal.label)");s=s.replace('fundamental_score: components.fundamental?.score ?? f.score?.score,','fundamental_score: StockApp.fundamentalAssessment(f,scoring).score,');s=s.replace('renderOverview(t,f,row,m);','renderOverview(t,f,row,m,scoring);');p.write_text(s,encoding='utf-8')
