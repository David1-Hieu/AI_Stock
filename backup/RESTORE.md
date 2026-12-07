# Khôi phục AI Stock trên máy Windows mới

Đây là snapshot mã nguồn local, bao gồm UI V4/V5 và bản sửa gateway retry mới nhất. Không mang lịch sử Git cũ vì `.env` ở các commit cũ có credential. Lịch sử repository gốc vẫn được giữ nguyên trên máy nguồn; không force-push hay sửa lịch sử đó.

## Clone và tải trọng số thật

```powershell
git lfs install
git clone https://github.com/David1-Hieu/AI_Stock.git
cd AI_Stock
git lfs pull
py -3.12 backup/verify_snapshot.py
```

Không dùng ZIP Download của GitHub thay cho clone LFS nếu chưa xác minh nó chứa trọng số thật. Checkpoint mặc định: `ai/sentiment/models/phobert_finetuned/phobert_finetuned.pth`, SHA-256 `1b867443f226a014273c1fc46b5dffa2edaa2f6cc1d8fc8b9c3f84f3cd7f9da9`. Tokenizer/config local nằm cùng thư mục. `model_prepare/phobert_finetuned.pth` là file khác hash, được giữ làm hiện vật huấn luyện, không thay checkpoint mặc định.

## Môi trường và cấu hình

```powershell
py -3.12 -m venv "$env:USERPROFILE\.venv"
& "$env:USERPROFILE\.venv\Scripts\Activate.ps1"
python -m pip install -r requirements.txt
# Để tái tạo đúng toàn bộ phiên bản package đã chụp trên Windows/Python 3.12:
# python -m pip install -r backup/environment/requirements-lock-windows-py312.txt
Copy-Item .env.example .env
```

Điền API key của chính bạn vào `.env`, không commit file đó. Đặt `MARKET_DATA_SOURCE=fhsc`, `FUNDAMENTAL_DATA_SOURCE=fhsc`, `FHSC_API_KEY` theo tài khoản bạn dùng. Nếu muốn kiểm tra thông tin phiên bản, xem `backup/environment/python-runtime.json` và endpoint `/api/diagnostics/runtime` chỉ trên localhost. Không cần frontend Node riêng: template/CSS/JS do Flask phục vụ.

PhoBERT dùng tokenizer local, giới hạn 256 và Underthesea 8.3.0 theo metadata/preprocessing đã lưu trong thư mục model. Giữ các biến tiền xử lý trong `.env.example` và tài liệu predictor; các biến chưa cấu hình dùng default trong code. Cấu hình Ollama là `config/llm.json`: cần cài Ollama và tải model được cấu hình riêng; repo không chứa model Ollama.

## SQLite và dữ liệu riêng

Theo lựa chọn của chủ dự án, bản public KHÔNG chứa `.env` thật, SQLite danh mục/hội thoại, secret hoặc gói mã hóa. Không cần khóa riêng để clone snapshot này; không có gói bí mật để giải mã. Khi chạy app lần đầu SQLite mới được tạo và danh mục/hội thoại ban đầu trống.

Để chuyển lịch sử riêng sau này, dùng SQLite Backup API ở máy nguồn khi backend vẫn đang chạy, kiểm `PRAGMA integrity_check`, rồi chuyển file qua kênh riêng. Dừng backend ở máy đích trước khi đặt bản sao vào `data/stock_analyze.db` hoặc cấu hình `STOCK_ANALYZE_DB`. Không copy file DB đang ghi bằng thao tác file thông thường. Snapshot nhất quán đã được kiểm tra tại máy nguồn nhưng giữ local, không đưa vào repo.

## Chạy và kiểm thử

```powershell
python -m unittest discover -s tests -p "test_*.py"
.\run.ps1
```

Mở `http://127.0.0.1:5000`. Nếu cổng đang có tiến trình, kiểm tra rồi dừng đúng Flask cũ trước khi chạy lại; không chạy thêm bản trùng. Các ca unittest dùng mock/fixture không thay thế kiểm tra FHSC thật. RSS, FHSC, Ollama và API key cần cấu hình trên máy mới để kiểm thử live.

Phạm vi và các loại đã loại nằm trong `scope.json`, `EXCLUSIONS.md`. Notebook giữ nguyên tham chiếu dataset gốc: tập dữ liệu nằm ngoài thư mục dự án không tự động được thêm vào bản sao này. Huấn luyện lại cần các tệp đầu vào được notebook ghi rõ.
