# AI KOC Studio - Workflow Commands

Tài liệu này tổng hợp toàn bộ các câu lệnh quan trọng được sử dụng để khởi tạo, phát triển và vận hành hệ thống AI KOC Studio trên máy local.

---

## 🐋 1. Quản Lý Docker Services (Cơ Sở Dữ Liệu & Redis)
Khởi chạy dịch vụ PostgreSQL và Redis chạy ngầm:
```bash
# Ở thư mục gốc (nơi chứa docker-compose.yml):
docker-compose up -d db redis
```

---

## 🐍 2. Backend Development Commands
Trước khi chạy, đảm bảo đã kích hoạt môi trường ảo (Virtual Environment):
```bash
# Kích hoạt venv trên Windows:
.\backend\venv\Scripts\Activate

# Kích hoạt venv trên Linux/macOS:
source backend/venv/bin/activate
```

### 2.1 Cài Đặt Thư Viện (Dependencies)
```bash
cd backend
pip install -r requirements.txt
```

### 2.2 Khởi Chạy Local Server (FastAPI)
```bash
# Chạy từ thư mục backend:
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- API Docs: `http://localhost:8000/docs` hoặc `http://localhost:8000/redoc`

### 2.3 Khởi Chạy Database Migrations (Alembic)
```bash
# Cấu hình/Tạo phiên bản migration tự động mới dựa trên các thay đổi model:
alembic revision --autogenerate -m "description_of_changes"

# Nâng cấp database lên phiên bản mới nhất:
alembic upgrade head

# Hạ cấp database về version trước đó:
alembic downgrade -1
```

### 2.4 Khởi Chạy Celery Async Worker
```bash
# Chạy worker từ thư mục backend để xử lý background tasks:
celery -A app.celery_app worker --loglevel=info --pool=prefork -c 2
```
*Lưu ý trên Windows: Celery chạy tốt nhất với pool `solo` hoặc `threads` nếu gặp vấn đề với `prefork`:*
```bash
celery -A app.celery_app worker --loglevel=info --pool=solo
```

---

## 🤖 3. Google/Grok Playwright Session Authorization
Playwright cần cookie/session đã đăng nhập để có thể tự động hóa. Chạy các lệnh này thủ công mỗi khi session hết hạn:

### 3.1 Khởi Tạo Session Đăng Nhập Google (Google Labs FX)
```bash
# Chạy từ thư mục backend:
python scripts/auth_generator_google.py
```
*Script sẽ mở trình duyệt dạng Chrome (Headed), hãy thực hiện đăng nhập tài khoản Google của bạn bằng tay, sau đó nhấn Enter ở Terminal để lưu trạng thái đăng nhập vào file JSON.*

### 3.2 Khởi Tạo Session Đăng Nhập Grok
```bash
# Chạy từ thư mục backend:
python scripts/auth_generator_grok.py
```

---

## ⚛️ 4. Frontend Development Commands

### 4.1 Cài Đặt Thư Viện
```bash
cd frontend
npm install
```

### 4.2 Khởi Chạy Frontend Dev Server (Vite)
```bash
# Chạy từ thư mục frontend:
npm run dev
```
- Giao diện dev server: `http://localhost:5173`

### 4.3 Build Frontend Production
Nếu bạn muốn build dự án cho môi trường production:
```bash
# Chạy từ thư mục frontend:
npm run build
```
*Lưu ý: Nếu trình biên dịch TypeScript (`tsc`) báo lỗi tắt tiến trình do quá giới hạn bộ nhớ (out of memory), hãy tăng dung lượng heap cho Node.js bằng lệnh sau:*
- **Windows (cmd)**: `set NODE_OPTIONS=--max-old-space-size=4096 && npm run build`
- **Linux/macOS/Git Bash**: `NODE_OPTIONS=--max-old-space-size=4096 npm run build`

---

## 🧪 5. Testing (Chạy Kiểm Thử)
Đảm bảo đã kích hoạt môi trường ảo ở thư mục `backend/` trước khi chạy test.

```bash
# Chạy tất cả unit & integration tests trong thư mục backend:
pytest

# Chạy test chi tiết kèm thông báo log:
pytest -v -s

# Chạy cụ thể một file test:
pytest tests/unit/test_schemas.py
```
