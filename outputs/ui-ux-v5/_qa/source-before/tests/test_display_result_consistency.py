"""Regressions for two independently observed UI presentation failures."""
import json,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class DisplayResultConsistencyTests(unittest.TestCase):
 def evaluate(self,expression):
  script="global.window=global;\n"+(ROOT/'static/js/common.js').read_text(encoding='utf-8')+"\nconsole.log(JSON.stringify("+expression+"));"
  result=subprocess.run(['node','-e',script],text=True,encoding='utf-8',capture_output=True,check=True)
  return json.loads(result.stdout)
 def test_success_empty_signals_does_not_use_storage_watch_default(self):
  result=self.evaluate("StockApp.signalInfo({action:'WATCH',analysis_date:'2026-12-01',payload:{symbol:'PVD',success:true,signals:[]}})")
  self.assertEqual(result['status'],'no_trigger');self.assertIsNone(result['action']);self.assertEqual(result['label'],'Không có tín hiệu kích hoạt')
 def test_explicit_completed_watch_is_not_no_trigger(self):
  result=self.evaluate("StockApp.signalInfo({action:'WATCH',payload:{success:true,system_action:'WATCH',signals:[]}})")
  self.assertEqual(result['status'],'complete');self.assertEqual(result['action'],'WATCH')
 def test_not_run_incomplete_and_failed_are_distinct(self):
  result=self.evaluate("['not_run','incomplete','failed'].map(signal_status=>StockApp.signalInfo({signal_status,system_action:'WATCH'}))")
  self.assertEqual([r['status'] for r in result],['not_run','incomplete','failed']);self.assertTrue(all(r['action'] is None for r in result));self.assertEqual(len({r['label'] for r in result}),3)
 def test_legacy_storage_action_is_not_evidence_of_execution(self):
  self.assertEqual(self.evaluate("StockApp.signalInfo({action:'WATCH',payload:{}})")['status'],'unknown')
 def test_error_does_not_turn_into_action(self):
  result=self.evaluate("StockApp.signalInfo({success:false,error:'Provider timeout',system_action:'WATCH'})")
  self.assertEqual(result['status'],'failed');self.assertIsNone(result['action'])
 def test_pvd_current_component_replaces_legacy_summary_only_for_display(self):
  result=self.evaluate("(()=>{const f={score:{score:28,summary_vi:'PVD đạt28/100'}},s={components:{fundamental:{score:51,reasons:['Doanh thu YoY tăng mạnh25%']}}};const before=JSON.stringify([f,s]);return {view:StockApp.fundamentalAssessment(f,s),unchanged:before===JSON.stringify([f,s])}})()")
  self.assertEqual(result['view']['score'],51);self.assertIn('51/100',result['view']['summary']);self.assertNotIn('28/100',result['view']['summary']);self.assertTrue(result['unchanged'])
 def test_zero_fundamental_is_valid_and_not_legacy_28(self):
  result=self.evaluate("StockApp.fundamentalAssessment({score:{score:28}},{components:{fundamental:{score:0,available:true}}})")
  self.assertEqual(result['score'],0);self.assertIn('0/100',result['summary'])
 def test_null_current_component_cannot_fall_back_to_legacy_score(self):
  result=self.evaluate("StockApp.fundamentalAssessment({score:{score:28}},{components:{fundamental:{score:null}}})")
  self.assertIsNone(result['score']);self.assertIn('Chưa đủ dữ liệu',result['summary'])
 def test_unavailable_component_is_not_zero(self):
  result=self.evaluate("StockApp.fundamentalAssessment({},{components:{fundamental:{score:0,available:false}}})")
  self.assertIsNone(result['score'])
 def test_legacy_without_current_component_is_identified(self):
  result=self.evaluate("StockApp.fundamentalAssessment({score:{score:28,summary_vi:'Điểm28'}},{})")
  self.assertEqual(result['score'],28);self.assertIn('bộ điểm cũ',result['summary'])
 def test_bank_partial_assessment_is_retained(self):
  result=self.evaluate("StockApp.fundamentalAssessment({bank_metrics:{partial_assessment:true}},{components:{fundamental:{score:65,warnings:['Thiếu NIM']}}})")
  self.assertIn('Đánh giá một phần',result['summary']);self.assertIn('Thiếu NIM',result['summary'])
if __name__=='__main__':unittest.main()
