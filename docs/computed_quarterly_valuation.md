# Định giá tự tính theo quý — chỉ nhóm hiển thị

## PVD Q3/2026 nghiệm thu
| Ô | JSON chưa làm tròn | UI |
|---|---:|---|
| EPS TTM ước tính | 975.4242317055515 | 975 đồng/cp |
| P/E TTM ước tính | 16.60815824892307 | 16,61 lần |
| BVPS | 18526.04063882765 | chú thích 18.526,041 đồng/cp |
| P/B | 0.874444805332365 | 0,87 lần |

Kỳ BCTC 2026-Q3; cửa sổ EPS 2025-Q4 – 2026-Q3. Giá đóng cửa gần nhất app: 16.200 đồng/cp ngày 20/11/2026, nguồn vnstock6:fhsc. Nguồn chưa xác nhận trạng thái điều chỉnh giá. Công bố BCTC 29/10/2026 nên giá 20/11/2026 không phải giá trước ngày công bố.

## Công thức
LNST TTM = 1.038.634.292.340 (FY2025) − 673.813.308.238 (9T2025) + 540.121.229.775 (9T2026) = 904.942.213.877 đồng.
EPS ước tính = LNST TTM / 927.742.191 CP phổ thông lưu hành cuối kỳ.
Vốn chủ phổ thông công ty mẹ = 17.475.076.995.110 − 287.687.462.290 − 0 = 17.187.389.532.820 đồng.
BVPS = vốn chủ phổ thông / 927.742.191 CP. Cổ phiếu quỹ đã nằm trong vốn chủ; không trừ lần nữa. Số CP lưu hành đã loại 416.000 CP quỹ khỏi 928.158.191 CP phát hành.
P/E = 16.200 / EPS TTM chưa làm tròn; P/B = 16.200 / BVPS chưa làm tròn. Decimal dùng cho phép tính; float JSON và làm tròn chỉ phục vụ hiển thị.

Lưu ý sửa số ghi trong báo cáo đọc trước: phép trừ vốn chủ đúng là 17.187.389.532.820; một dòng diễn giải cũ ghi nhầm 17.187.389.532.820 (lệch 40.000 đồng). Đầu vào gốc và kết quả BVPS/P/B tính bằng công cụ vẫn dùng đúng tổng vốn chủ trừ lợi ích không kiểm soát.

## Nguồn và phạm vi
Các số BCTC trong config/valuation_statement_evidence.json có URL, kỳ, định nghĩa, đơn vị, trang PDF: FY2025 trang9 mã61; Q3/2026 trang35 cột lũy kế năm nay/năm trước mã61; vốn chủ trang34 mã400/429; cổ phiếu trang55 V.18(d). Đây là sổ đầu vào đã đối chiếu, không tự cập nhật. Hiện có PVD Q3/2026; thuật toán áp dụng cho mọi mã/kỳ có bộ đầu vào đúng hợp đồng. Thiếu bằng chứng trả N/A, không lấy FHSC hoặc năm thay thế.
Ưu tiên nguồn EPS TTM có xác minh định nghĩa và cửa sổ; nhánh ước tính dùng lợi nhuận công ty mẹ và CP cuối kỳ. Chưa xác nhận EPS cơ bản TTM với tử số điều chỉnh/bình quân gia quyền, nên nhãn P/E và EPS đều ghi ước tính.

Giá: quý mới nhất có bản ghi dùng giá đóng cửa gần nhất có trong technical bundle; quý cũ tìm phiên cuối quý trong chart đã tải, chỉ dùng khi lịch sử bao phủ kỳ. Nếu thiếu lịch sử trả N/A, không dùng giá hiện tại thay thế. Nếu biết công bố sau ngày giá thì ghi tính hồi cứu; nếu thiếu ngày công bố ghi chưa xác minh. Không gọi thêm dữ liệu giá/BCTC.
Giữ nguyên pe/pb/eps quý FHSC trong JSON nguồn; UI Quý chỉ đọc display_valuation. Nhánh Năm tiếp tục đọc fundamental.ratios, giữ nguyên truy vấn/mapping/cache. Các đầu vào tự tính gắn sau scoring; không đổi scorer/bộ lọc/YoY.

## File
- services/quarterly_display_valuation.py (mới): ngày giá, đơn vị, BVPS và tỷ số, lỗi từng ô.
- services/valuation_ttm_display.py: giữ chuỗi Decimal cho EPS nguồn xác minh.
- config/valuation_statement_evidence.json: thêm ngày công bố và đầu vào vốn chủ Q3.
- services/analysis_service.py: gắn display_valuation sau scoring.
- static/js/analysis_page.js: chỉ nhóm Quý dùng tự tính, metadata và lý do N/A; Năm giữ nguyên.
- tests/test_quarterly_display_valuation.py, cập nhật tests/test_quarterly_valuation.py, scripts/verify_ttm_display_ui.py.

## Kiểm tra
93 unittest đạt, 3.329 giây; JS syntax đạt. Endpoint thực chạy trên Flask test client với gateway phát lại, scoring so bằng toàn bộ object với trước; YoY vẫn25.01/-70.5 và bảng4quý. PVD năm2025 UI15,17/0,94/1.868.
Browser: PVD quý/Năm, chọn Q2 cửa sổ đổi và N/A khi thiếu dữ liệu, HPG/PVD không lẫn số, thiếu EPS vẫn P/B, thiếu equity vẫn EPS/P/E, nhóm mobile nằm trong viewport, bộ chọn không thêm request.
Chỉ phát lại dữ liệu, không gọi mới FHSC trong lượt này. Ảnh/JSON/log tại docs/verification/computed-quarterly-valuation/.
Header tìm kiếm mobile có tràn sẵn ngoài phạm vi nhóm; không sửa trong lượt này. Không xuất lại Netlify.
