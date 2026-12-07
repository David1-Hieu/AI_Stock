# EPS TTM trong nhóm tỷ số quý

## Ca nghiệm thu PVD Q3/2026
| Chỉ tiêu | UI | Kỳ | Nguồn |
|---|---|---|---|
| P/E | N/A | 2026-Q3 | FHSC pe=null |
| P/B | 1,00 lần | 2026-Q3 | FHSC pb=0.99665 |
| EPS TTM ước tính | 975 đồng/cp | Q4/2025–Q3/2026 | BCTC hợp nhất PV Drilling đã đối chiếu |
| P/E năm | 15,17 lần | 2025 | FHSC |
| P/B năm | 0,94 lần | 2025 | FHSC |
| EPS năm | 1.868 đồng/cp | 2025 | FHSC |

## Công thức/đầu vào
LNST công ty mẹ 4 quý / cổ phiếu phổ thông lưu hành cuối kỳ.
- FY2025: 1.038.634.292.340 đồng, BCTC hợp nhất kiểm toán 2025 bản VND, trang PDF 9, mã 61.
- Trừ 9T2025: 673.813.308.238 đồng, BCTC hợp nhất Q3/2026 bản VND, trang PDF 35, mã 61 cột lũy kế năm trước.
- Cộng 9T2026: 540.121.229.775 đồng, cùng báo cáo/trang/mã, cột năm nay.
- Tổng TTM: 904.942.213.877 đồng.
- Cổ phiếu cuối kỳ: 927.742.191 = 928.158.191 phát hành − 416.000 cổ phiếu quỹ; trang PDF 55, V.18(d), BCTC hợp nhất Q3/2026.
- Kết quả: 975,424231705551… đồng/cp, hiển thị 975. Không ghi nhận là EPS cơ bản TTM đã xác minh: còn thiếu tử số EPS điều chỉnh và bình quân gia quyền hồi tố. Không dùng 979 từ chuỗi lợi nhuận cũ; không dùng EPS riêng quý 57.

Đầu vào công khai có URL nguồn, số trang, định nghĩa, kỳ và đơn vị được lưu tại config/valuation_statement_evidence.json. Đây là sổ bằng chứng đã đối chiếu, không phải nguồn tự cập nhật. Hiện chỉ có PVD Q3/2026. Các mã/quý khác chưa có đủ bằng chứng trả N/A, không dùng số PVD hoặc quý gần nhất thay thế. Có thể tính từ bốn quý riêng hoặc FY−YTD+cùng kỳ YTD hiện tại với pattern đúng cửa sổ. Khi có nguồn EPS TTM xác minh định nghĩa và đúng cửa sổ, ưu tiên nguồn đó.

## Phạm vi
Thêm dịch vụ services/valuation_ttm_display.py; services/analysis_service.py gắn eps_ttm vào nhóm tỷ số quý sau khi chấm điểm; static/js/analysis_page.js render riêng ô EPS TTM, chú thích và link BCTC. Dữ liệu FHSC pe/pb/eps gốc vẫn nguyên; chế độ Năm không đổi. Không thêm request FHSC, không sửa scorer/bộ lọc/BCTC/YoY. Không xuất lại Netlify trong lần này.

## Kiểm thử
83 unittest đạt (3,227 giây); JS syntax đạt. Fixture gateway → parser → endpoint Flask chạy thực (không gọi lại FHSC), sau đó browser phát lại endpoint. Kiểm tra Q3/2026, Năm 2025, Q2/2026 thiếu đầu vào và đổi cửa sổ, PVD→HPG→PVD, ưu tiên EPS TTM xác minh, thiếu file/bản ghi/số CP/lợi nhuận, mẫu số 0, lãi 0 hợp lệ. Scoring PVD toàn bộ giữ nguyên; YoY 25.01/-70.5 và bảng vẫn bốn quý. Bộ chọn không phát sinh API.

Ảnh/JSON/log: docs/verification/ttm-display/. Nhóm mới được kiểm tra desktop1440/mobile390. Header tìm kiếm mobile có tràn sẵn ngoài phạm vi nhóm, không sửa trong lượt này.

File kiểm tra: tests/test_valuation_ttm_display.py, cập nhật tests/test_quarterly_valuation.py, scripts/verify_ttm_display_ui.py.
