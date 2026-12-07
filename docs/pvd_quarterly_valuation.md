# P/E, P/B, EPS theo quý và năm

## Xác minh nguồn thật
Vnstock 6.0.1, gateway hiện có gọi `Fundamental("fhsc").equity("PVD").ratio(period="quarter")`. HTTP thực tế: `/market/company-financial/analysis?symbol=PVD&period=quarterly`, 6 trang, tất cả HTTP 200. Không thay giới hạn tần suất hoặc phân trang.

| Kỳ | Trường | API gốc | JSON Flask | UI |
|---|---|---:|---:|---|
| 2026-Q3 | pe | null | null | N/A |
| 2026-Q3 | pb | 0.99665 | 0.99665 | 1,00 lần |
| 2026-Q3 | eps | null | null | N/A |
| 2025 | pe | 15.173 | 15.17 | 15,17 lần |
| 2025 | pb | 0.944454 | 0.94 | 0,94 lần |
| 2025 | eps | 1868.450531 | 1868.45 | 1.868 đồng/cp |

Dữ liệu quý mới được lấy trực tiếp FHSC trong lượt này. Dữ liệu năm được phát lại từ lần đối chiếu trước, không gọi lại năm. API gốc có `year=2026`, `quarter=3`; Vnstock trả `source=fhsc`, `provider=vnstock6:fhsc`, route `fundamental.equity.ratio`, profile v5. Không có định nghĩa EPS basic/diluted/quarter/TTM hoặc ngày giá tính tỷ số. EPS quý đang null; đơn vị đồng/cp là nhãn chuẩn hóa ứng dụng, không phải chứng cứ xác nhận định nghĩa EPS từ API. Không tự ghép giá phiên 20/11/2026 vào tỷ số Q3.

## Triển khai
- `fundamental.get_quarterly_valuation_ratios`: đọc bảng ratio/quarter qua cache hiện có, chọn đúng year/quarter và sắp giảm dần, giữ số gốc không thay null. Không gọi bảng năm khi thiếu quý.
- `services/analysis_service.py`: thêm trường `fundamental.quarterly_valuation_ratios` sau bước chấm điểm. Không sửa `ratios` năm hoặc đầu vào scorer; trường này chỉ phục vụ nhóm hiển thị mới.
- `static/js/analysis_page.js`: bộ chọn Quý/Năm và kỳ, mặc định quý mới nhất có bản ghi. P/E/P/B/EPS có nhóm riêng; ROE/ROA và điểm giữ dữ liệu phân tích cũ. Chuyển bộ chọn chỉ render local, không gọi API mới. Thiếu bản ghi/cột hiển thị thông báo và N/A, không fallback năm.
- `static/css/cyan_workspace.css`: fieldset responsive.
- Cache phân biệt `(symbol, ratio, quarter/year, lang, source)` tại fundamental và cache theo request ở gateway. PVD lần lạnh thêm một lần tải bảng quý (6 HTTP trang hợp lệ); lượt có cache dùng lại bảng. Chấm điểm/bộ lọc không gọi hàm quý.

## Kiểm tra
77 unittest đạt (3.190 giây), gồm parser quý, null, thiếu quý, cache request tách quý/năm, endpoint replay giữ nguyên annual ratios, YoY và toàn bộ scoring. PVD vẫn điểm cơ bản 51, final 54.94; YoY 25.01/-70.5; 4 quý KQKD.
Browser Edge: Q3/2026, năm 2025, đổi quý, không có request do thao tác bộ chọn, thiếu bảng quý vẫn không dùng số năm, mobile 390 không tràn ngang. Đã mở ảnh desktop quý/năm và mobile để đối chiếu. JS syntax đạt.
Endpoint và UI dùng phát lại frame gateway đã thu; không gọi lại toàn bộ BCTC ở bước hồi quy. Không cập nhật Netlify demo trong phạm vi lần này.

Ảnh, JSON nguồn và endpoint: `docs/verification/pvd-quarterly/`.
