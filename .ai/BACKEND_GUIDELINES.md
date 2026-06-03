# AI KOC Studio - Backend Coding Guidelines

Tài liệu này hướng dẫn cách viết code Backend thống nhất và chuẩn hóa cho hệ thống AI KOC Studio sử dụng **FastAPI**, **SQLAlchemy 2.0 Async**, **Pydantic v2**, và **Celery**.

---

## 🔑 1. Quản Lý Cấu Hình (Settings)
- Sử dụng **Pydantic Settings v2** trong `app/core/config.py`.
- Mọi trường cấu hình cấu hình phải được định nghĩa kiểu rõ ràng và đọc trực tiếp từ `.env`.
- Ví dụ mẫu:
  ```python
  from pydantic_settings import BaseSettings, SettingsConfigDict

  class Settings(BaseSettings):
      DATABASE_URL: str
      REDIS_URL: str
      SECRET_KEY: str
      GEMINI_API_KEY: str
      
      model_config = SettingsConfigDict(
          env_file=".env",
          env_file_encoding="utf-8",
          extra="ignore"
      )
  
  settings = Settings()
  ```

---

## 🗄 2. Database & SQLAlchemy 2.0 Async Pattern
Chúng ta dùng SQLAlchemy 2.0 async engine với driver `asyncpg`. Hãy tuân thủ các quy tắc sau:

### 2.1 Async Session
- Luôn sử dụng `AsyncSession` từ `sqlalchemy.ext.asyncio`.
- Session được truyền thông qua Dependency Injection trong FastAPI (`Depends(get_db)`).
- Khi sửa đổi dữ liệu, hãy gọi `await db.commit()` và `await db.refresh(instance)`.

### 2.2 Định nghĩa Model
- Kế thừa từ `Base = declarative_base()`.
- Sử dụng `Mapped` và `mapped_column` (kiểu Type-safe của SQLAlchemy 2.0).
- Ví dụ định nghĩa JSONB column (postgres native):
  ```python
  from sqlalchemy.dialects.postgresql import JSONB, UUID
  from sqlalchemy.orm import Mapped, mapped_column
  
  class KOCProfile(Base):
      __tablename__ = "koc_profiles"
      
      id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
      phase_status: Mapped[dict] = mapped_column(JSONB, default=dict)
  ```
- **Lưu ý Cực Kỳ Quan Trọng**: Khi thay đổi nội dung của một trường JSONB (như `phase_status`), SQLAlchemy có thể không tự phát hiện thay đổi để update vào DB. Phải dùng `flag_modified` từ `sqlalchemy.orm.attributes`:
  ```python
  from sqlalchemy.orm.attributes import flag_modified
  
  koc.phase_status["phase_2"] = "passed"
  flag_modified(koc, "phase_status")
  await db.commit()
  ```

---

## 🛡 3. Pydantic v2 Schemas
- Sử dụng `ConfigDict` thay vì class `Config` cũ.
- Khi chuyển đổi ORM model sang schema, dùng `model_config = ConfigDict(from_attributes=True)`.
- Định nghĩa validate dữ liệu bằng `@field_validator` hoặc `@model_validator`:
  ```python
  from pydantic import BaseModel, Field, field_validator
  
  class KOCProfileCreate(BaseModel):
      name: str = Field(..., min_length=2, max_length=100)
      audience: list[str]
      
      @field_validator("audience")
      @classmethod
      def check_audience_not_empty(cls, v: list[str]) -> list[str]:
          if not v or len(v) == 0:
              raise ValueError("Audience list cannot be empty")
          return v
  ```

---

## 🤖 4. Playwright Web Automation & Anti-Detection
Tương tác với các dịch vụ AI như Google Labs FX hay Grok cần tránh việc bị phát hiện là Bot.

### 4.1 Khởi Tạo Browser Context Cho Chạy Tác Vụ (Worker/Stealth)
Luôn cấu hình chống fingerprinting bằng các đối số sau:
```python
context = await browser.new_context(
    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    viewport={"width": 1366, "height": 768},
)

# Chạy init script để xóa biến navigator.webdriver và giả lập plugin trình duyệt thật
await page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
    window.chrome = { runtime: {} };
""")
```

### 4.2 Lưu Trữ Session Đăng Nhập
- Sử dụng `await context.storage_state(path=...)` để lưu trạng thái đăng nhập (cookies, localStorage) sau khi đăng nhập thủ công thành công qua script standalone.
- Khi khởi chạy worker tự động, load lại trạng thái này bằng `browser.new_context(storage_state=path)`.

---

## ⚡ 5. Celery Async Workers
- Định nghĩa task trong thư mục `backend/app/koc_studio/workers/`.
- Sử dụng decorator `@celery_app.task(bind=True)`.
- Theo dõi trạng thái task chặt chẽ (PENDING -> STARTED -> SUCCESS / FAILURE).
- Luôn bắt lỗi (`try/except`) toàn bộ task để ghi nhận lỗi chi tiết vào Celery Result và không làm chết worker.
- Ví dụ task:
  ```python
  @celery_app.task(bind=True)
  def generate_portrait_task(self, koc_id: str):
      self.update_state(state="STARTED", meta={"message": "Initializing browser..."})
      try:
          # Thực hiện Playwright logic...
          return {"status": "success", "file_path": "..."}
      except Exception as e:
          self.update_state(state="FAILURE", meta={"error": str(e)})
          raise e
  ```

---

## ⚠️ 6. Xử Lý Lỗi (Exception Handling)
- Trong FastAPI routers, sử dụng các exception có sẵn của FastAPI: `raise HTTPException(status_code=404, detail="...")`.
- Trong Service layer, raise custom exceptions kế thừa từ một class Exception chung của module (được định nghĩa trong `app/koc_studio/workers/exceptions.py` hoặc tương đương) và bắt chúng tại router để trả về HTTP status code phù hợp.
- Tránh việc trả về cấu trúc JSON lỗi tùy tiện, luôn tuân thủ chuẩn của FastAPI (`{"detail": "..."}`).
