# AI Stock — UI/UX V4: kết quả kiểm chứng

Ngày 2026-12-07T01:14:45+07:00. HEAD `cd0f683ce7074e1d4b2401729d39cb8a8996c772`, nhánh `main`; giữ working tree local, không commit.

## Phạm vi và nguyên nhân đã quan sát

- Review trực tiếp 42 PNG ZIP cũ và chụp lại 32 khung baseline cùng dữ liệu SQLite. Computed styles lưu tại outputs/ui-ux-v4/_qa/before-audit.json. Helper CUA không khởi tạo do cwd cũ không tồn tại (error 267); dùng Edge/Playwright đã có trong môi trường, không cài dependency.
- Mobile 390: stock header cũ 385,4 px; dải điểm bắt đầu y=655,3 và tab y=913,6. Sau V4 header khoảng 308,9 px, tab y=692,1. Disclosure bỏ dòng metadata/lịch sử khỏi luồng nhìn chính nhưng giữ mọi link và thời điểm.
- Chart cũ ép min-width 600 px; khung thực chỉ khoảng 294 px, scrollLeft mặc định 0 nên đang nhìn đoạn lịch sử cũ. V4 chọn 30 điểm cuối từ chart đã tải; SVG giữ nến đọc được, All/60 tiếp tục có cuộn và mặc định về cuối. Không thay chart_days, OHLCV, rule màu nến hoặc chỉ báo.
- ZIP cũ cột mã mất ở cuối; baseline mới đã có sticky và bounding x=mép khung. Không kết luận sai là thiếu khai báo sticky. Chọn tiếp tục sticky thay card vì bảng/cột đã có và giữ so sánh desktop; bổ sung nền đặc/z-index/border-separate, kiểm ở cả 6 viewport.
- PVD Tổng quan đọc annual f.ratios[0] / bank_metrics theo luồng cũ. Giữ số, thêm năm/kỳ vào nhãn, phân biệt với display_valuation Quý. Không tự đổi P/E hoặc điểm để đồng nhất.
- Không có tên doanh nghiệp/sàn đã xác minh trong symbol_meta của bản PVD này (chỉ symbol/exists/is_bank/sector_group/fundamental_mode), nên không thêm tên hoặc sàn phỏng đoán và không gọi profile mới chỉ để trang trí.

## Hướng thiết kế

Sản phẩm: bảng nghiên cứu cổ phiếu Việt Nam theo bản phân tích đã lưu. Tính cách: điềm tĩnh, chính xác, dễ đối chiếu. Không gian: bàn nghiên cứu cuối phiên, navy/cyan có sẵn. Điểm nhìn: biểu đồ và cụm giá–ngày dữ liệu. Dấu hiệu xuyên suốt: mốc phiên nằm cạnh số mà nó mô tả. Áp dụng Unslop (Damir Sokolovsky, CC BY 4.0) ở mức tinh chỉnh, không thêm hero/asset trang trí.

## File thay đổi trong lượt này

- `templates/base.html`
- `templates/screener.html`
- `templates/settings.html`
- `templates/stock_analysis.html`
- `templates/components/chatbot.html`
- `templates/components/sidebar.html`
- `static/js/analysis_page.js`
- `static/js/chatbot.js`
- `static/js/news_components.js`
- `static/js/screener_page.js`
- `static/js/shell.js`
- `static/css/refinement_v4.css`
- `tests/test_analysis_entry_ux_v1.py`

Diff riêng lượt này: `outputs/ui-ux-v4/_qa/presentation-only.diff`. Hash 131 tệp còn lại trong bộ snapshot không đổi, trong đó backend tài chính, điểm số, gateway, scheduler, cấu hình và .env. M04/F04 trong docs/verification/system-audit giữ nguyên.

## Kết quả

- 359 unittest đạt / 114,601 s: `_qa/unittest-release.log`.
- 48 trang/viewport đạt; 7 nhóm thao tác chính + 6 nhóm bổ sung đạt. `_qa/verification.json`, `_qa/extra-checks.json`. Không JavaScript error, không horizontal body overflow. Biểu đồ mặc định 30 phiên vừa cả 390 và 360; All vẫn có thể xem lịch sử.
- Job QA `282b94dfd384401b990722fdf209424b`: 1 profile replay, 1 full-finance replay; đi Theo dõi trong lúc chạy, quay lại và F5 không thêm phân tích. Giữ filter/sort/scrollY 147; filter PVD cũng khôi phục đúng.
- Job QA `c9a80797cd354ccd96960b2a87a2ae90`: PVD làm nền, chuyển ACB (giá đã lưu 19,85); PVD hoàn tất không ghi đè ACB.
- Main Flask 5000 PID 34112 sau restart run.ps1; main capture 42 khung, 8 khung bổ sung cùng tọa độ, không block-write/JS error. Chat riêng dùng SQLite sao trên 5012; câu RSI trả 50,74 / trước 53,42 / −2,68 như UI. Không tuyên bố chạy Qwen thật.

## Giới hạn còn lại

- Không đánh giá lại tài chính, dữ liệu live FHSC hoặc chất lượng PhoBERT trong đợt UI. Các active-run, timeout, partial-case dùng replay có ghi nhãn; không dùng dữ liệu giả che lỗi.
- Ollama thật chưa có model được chọn. Chưa có metadata model đang nạp/resident từ endpoint cũ; không gọi thêm service hoặc đổi backend chỉ để ghi “sẵn sàng”. RSS vẫn có cảnh báo thật.
- Chưa thao tác IME trên thiết bị điện thoại vật lý. 360×800 cần cuộn nhẹ để thấy hàng kết quả đầu tiên, bảng rộng vẫn cuộn trong khung.
- Trong runtime chính scheduler có sẵn vẫn hoạt động; không đổi .env hoặc tắt tác vụ của người dùng để tạo trạng thái đẹp.

## Bàn giao

[ZIP trước/sau](../../../outputs/ui-ux-v4/AI_Stock_UI_UX_V4.zip) · [README và danh mục](../../../outputs/ui-ux-v4/README.md). 50 cặp ảnh, mỗi phía 21 desktop + 29 mobile. 42 cặp chính, 8 cặp cùng scrollY tuyệt đối.
