# PVD — sửa YoY và ghi rõ kỳ tỷ số

## Trước / sau bằng cùng payload
| Trường | Trước | Sau |
|---|---:|---:|
| revenue_yoy | null | 25.01 |
| profit_yoy | null | -70.5 |
| growth_period | thiếu | 2026-Q3 |
| P/E | 15.17 | 15.17 |
| P/B | 0.94 | 0.94 |
| EPS đồng/cp | 1868.45 | 1868.45 |
| Kỳ tỷ số | 2025 (chưa hiển thị cạnh nhóm) | 2025, nguồn FHSC |
| Điểm quality hiển thị | 51 | 51 |
| Điểm fundamental.py legacy | 28 | 28 |
| Điểm tổng hợp | 54.94 | 54.94 |

## Thay đổi
- services/derived_financial_metrics_safe.py: chọn kỳ mới nhất theo năm/quý, dùng revenue_growth_yoy/profit_growth_yoy của chính kỳ đó. Nếu field chưa tồn tại trong dữ liệu cũ, chỉ tính với đúng cùng kỳ năm trước. Null tường minh được giữ nguyên; 0 hợp lệ; mẫu số 0/thiếu kỳ trả null. Chỉ YoY top-level được đồng bộ lại, tránh giữ giá trị cũ khác kỳ.
- fundamental.py: _safe_growth dùng helper chung (current-base)/abs(base)*100, làm tròn 2 chữ số. Scorer legacy và nhận xét chọn đúng kỳ, không lấy YoY của quý cũ nếu quý đang xem thiếu. Nhận xét dùng “Biến động ... YoY [kỳ]”, giữ LNST toàn doanh nghiệp. Thêm source từ attrs của bản ghi tỷ số.
- screening/scoring_engine.py: đồng bộ lựa chọn kỳ YoY và fallback dữ liệu cũ; toàn bộ ngưỡng điểm/trọng số giữ nguyên. Không dùng dữ liệu quý cũ để chấm tăng trưởng cho quý mới thiếu dữ liệu.
- static/js/analysis_page.js: nhãn Nguồn / Kỳ dữ liệu cạnh nhóm tỷ số, không suy ra EPS TTM hoặc ngày giá của tỷ số. Ngày phiên giá biểu đồ độc lập. Hiển thị kỳ và định nghĩa tăng trưởng.
- tests/test_yoy_period_regression.py và tests/fixtures/pvd_finance_replay.json: 8 hồi quy với dữ liệu thực đã thu. Fixture chỉ gồm bảng công khai, không có thông tin xác thực.

## Xác minh
- Phát lại bảng gateway đã thu thật từ FHSC ở lượt truy vết, chạy parser/summary/scorer thực qua GET /api/analysis-data/PVD?chart_days=90. HTTP 200; 4 lần tải bảng gateway, không phát sinh mạng FHSC. Vẫn 4 quý hiển thị.
- Browser Edge trên template Flask, phát lại JSON endpoint vừa tính: Revenue YoY 25,0%, Profit YoY -70,5%, bảng Q3/2026 khớp; nhận xét -70.50%. Nguồn FHSC, kỳ 2025; giá phiên 20/11/2026 riêng.
- 73 unittest đạt, 2.607 giây. node --check đạt.
- Trường hợp: cùng kỳ ngoài 4 dòng, danh sách đảo thứ tự, 0%, mẫu số 0, thiếu kỳ, mẫu số âm, field null và fallback dữ liệu cũ.
- PVD không tăng điểm vì scorer trước sửa đã đọc đúng các field YoY trong bảng. Sửa lần này làm ô tổng hợp có dữ liệu đúng; không bổ sung đầu vào mới cho điểm PVD.

## Giới hạn
Lượt sửa không gọi FHSC lấy mới. Payload gốc được thu thật ở lượt truy vết trước: 36 request/63.123 giây lấy mới, 1 request/1.716 giây dùng cache. Không xác nhận thêm định nghĩa EPS/BVPS hoặc ngày giá dùng tính tỷ số từ nguồn. Không sửa Netlify demo trong phạm vi lần này.

Ảnh và JSON đối chiếu: docs/verification/pvd-yoy-fix/.
