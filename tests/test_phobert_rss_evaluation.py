"""Synthetic contracts only; these are not RSS quality-evaluation labels."""
import copy,unittest
from scripts.evaluate_phobert_rss import validate_rows,summarize
class RSSAnnotationEvaluationTests(unittest.TestCase):
 def setUp(self):
  self.manifest={'items':[{'id':'FIXTURE-1','title':'Tiêu đề giả lập','source':'QA','url':'https://example.org/fixture','published_at':'2026-01-01T00:00:00+07:00'}]}
  self.row={'row':6,'id':'FIXTURE-1','title':'Tiêu đề giả lập','source':'QA','url':'https://example.org/fixture','label':'Trung tính','notes':''}
 def test_valid_neutral_zero_mapping(self):self.assertEqual(validate_rows([self.row],self.manifest)[0]['gold'],1)
 def test_all_three_labels(self):
  for label,gold in [('Tiêu cực',0),('Trung tính',1),('Tích cực',2)]:
   row=dict(self.row,label=label);self.assertEqual(validate_rows([row],self.manifest)[0]['gold'],gold)
 def test_blank_rejected(self):
  with self.assertRaisesRegex(ValueError,'nhãn trống'):validate_rows([dict(self.row,label='')],self.manifest)
 def test_invalid_rejected(self):
  with self.assertRaisesRegex(ValueError,'không hợp lệ'):validate_rows([dict(self.row,label='positive')],self.manifest)
 def test_duplicate_id_rejected(self):
  with self.assertRaisesRegex(ValueError,'ID trùng'):validate_rows([self.row,self.row],self.manifest)
 def test_missing_id_rejected(self):
  with self.assertRaisesRegex(ValueError,'Thiếu ID'):validate_rows([],self.manifest)
 def test_unknown_id_rejected(self):
  with self.assertRaisesRegex(ValueError,'không thuộc'):validate_rows([dict(self.row,id='FOREIGN')],self.manifest)
 def test_changed_title_rejected(self):
  with self.assertRaisesRegex(ValueError,'title đã thay đổi'):validate_rows([dict(self.row,title='Đã sửa')],self.manifest)
 def test_unresolved_review_rejected(self):
  with self.assertRaisesRegex(ValueError,'chờ rà lại'):validate_rows([dict(self.row,notes='RÀ LẠI: hai doanh nghiệp trái chiều')],self.manifest)
 def test_metrics_names_and_confusion_orientation(self):
  r=summarize([0,1,2],[0,2,1]);self.assertEqual(r['class_counts'],{'Tiêu cực':1,'Trung tính':1,'Tích cực':1});self.assertEqual(r['confusion_matrix'],[[1,0,0],[0,0,1],[0,1,0]]);self.assertAlmostEqual(r['macro_f1'],1/3)
 def test_missing_class_support_reported_not_imputed(self):
  r=summarize([1,1],[1,1]);self.assertEqual(r['class_counts']['Tiêu cực'],0);self.assertEqual(r['per_class']['Tiêu cực']['support'],0)

 def test_resolved_review_note_allowed(self):
  rows=validate_rows([dict(self.row,notes='Đã rà lại và chốt với người gán thứ hai')],self.manifest);self.assertEqual(len(rows),1)
