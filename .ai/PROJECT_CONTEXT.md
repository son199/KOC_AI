# AI KOC Studio - Project Context

Dự án này là hệ thống **AI KOC Studio** giúp tự động hóa quá trình xây dựng định danh KOC (Key Opinion Consumer) ảo, tạo kịch bản bán hàng bằng AI, tạo giọng nói (TTS), tạo hình ảnh chân dung và video tiếp thị liên kết (Affiliate Video).

---

## 🏗 Kiến Trúc Hệ Thống & Tech Stack

### 1. Backend Layer
- **Framework**: FastAPI (Async-native, Python 3.10+)
- **Database ORM**: SQLAlchemy 2.0 (sử dụng AsyncSession + asyncpg)
- **Database**: PostgreSQL 16 (Hỗ trợ JSONB lưu trữ cấu hình linh hoạt)
- **Task Queue**: Celery (Xử lý các tác vụ Playwright nặng như sinh ảnh/video mất 1-3 phút)
- **Message Broker & Cache**: Redis
- **Automation**: Playwright (Async Python API) dùng để crawl/tương tác với Google Labs FX và Grok.
- **LLM/AI Engine**: Google Gemini (Flash/Pro) cho kịch bản, và OmniVoice API cho TTS.
- **Migration**: Alembic

### 2. Frontend Layer
- **Framework**: React 18 + Vite 5 + TypeScript
- **State Management**: Zustand (Client state & Draft KOC profile)
- **Server State**: TanStack Query v5 (React Query)
- **Form Management**: React Hook Form + Zod (Validation)
- **UI & Styling**: TailwindCSS + Shadcn/ui + Radix UI
- **Routing**: React Router DOM v6
- **HTTP Client**: Axios (có interceptors xử lý JWT và refresh token)

---

## 📂 Tổ Chức Thư Mục Dự Án (Project Structure)

```
ai-koc-affiliate-tool/
│
├── backend/
│   ├── alembic/                          # DB migrations
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── main.py                       # FastAPI app factory, lifespan
│   │   ├── core/
│   │   │   ├── config.py                 # Cấu hình Pydantic Settings
│   │   │   ├── security.py               # Xác thực JWT
│   │   │   └── dependencies.py           # get_db, get_current_user
│   │   ├── database.py                   # Async engine & Session
│   │   ├── celery_app.py                 # Cấu hình Celery instance
│   │   └── koc_studio/
│   │       ├── models/
│   │       │   ├── koc_profile.py        # SQLAlchemy Model
│   │       │   └── schemas.py            # Pydantic v2 schemas
│   │       ├── api/
│   │       │   └── v1/
│   │       │       ├── router.py         # Root API router
│   │       │       ├── koc_router.py     # CRUD /kocs
│   │       │       └── visual_router.py  # Image/Video trigger routers
│   │       ├── services/
│   │       │   ├── koc_service.py        # Logic CRUD & KOC readiness check
│   │       │   ├── gemini_service.py     # Gọi Gemini API sinh kịch bản
│   │       │   └── voice_service.py      # Gọi OmniVoice sinh giọng nói
│   │       ├── workers/
│   │       │   ├── google_labs_worker.py # Task sinh ảnh chân dung (Playwright)
│   │       │   └── grok_worker.py        # Task Grok AI (Playwright)
│   │       └── prompts/
│   │           └── visual_prompt.j2      # Jinja2 template cho prompts
│   ├── scripts/
│   │   ├── auth_generator_google.py      # Chạy thủ công tạo session đăng nhập Google
│   │   └── auth_generator_grok.py        # Chạy thủ công tạo session đăng nhập Grok
│   └── tests/                            # Unit & Integration Tests
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── layout/                   # Sidebar, Navbar
    │   │   └── ui/                       # Shadcn components
    │   ├── features/
    │   │   └── koc_studio/
    │   │       ├── components/           # Form, Panels cho từng Phase
    │   │       ├── hooks/                # useKOCProfile, useTaskStatus
    │   │       └── pages/                # KOCListPage, KOCDetailPage
    │   ├── store/
    │   │   └── kocStore.ts               # Zustand store
    │   ├── lib/
    │   │   └── api.ts                    # Axios client
    │   └── types/
    │       └── koc.ts                    # TypeScript types/interfaces
```

---

## 🎯 Quy Trình Các Phase của KOC (Roadmap Phases)

Mỗi hồ sơ KOC sẽ đi qua các Phase trạng thái (`phase_status` lưu dạng JSONB trong DB):
1. **Phase 1 (KOC Core Identity)**: Tạo thông tin cơ bản (Tên, thị trường, độ tuổi, cá tính, ngách).
2. **Phase 2 (KOC Visual Identity)**: Playwright auto đăng nhập Google Labs FX -> tạo ảnh chân dung từ mô tả cá tính -> lưu về máy dưới tên `portrait.png`.
3. **Phase 3 (KOC Voice Identity)**: Ghi âm giọng nói mẫu hoặc sinh file `sample_voice.mp3` sử dụng OmniVoice TTS.
4. **Phase 4 (KOC Speaking Style & Script)**: Dùng Gemini API sinh kịch bản video dựa trên giọng nói/phong cách của KOC.
5. **Phase 5 (KOC Sales Brain)**: Tích hợp tư duy bán hàng, sinh phản hồi và xử lý phản đối của khách hàng.
6. **Phase 6 (Compliance Guard)**: Kiểm duyệt kịch bản xem có vi phạm chính sách của TikTok Shop, Shopee, v.v.
7. **Phase 7 (Video Production)**: Tạo video hoàn chỉnh (ghép hình ảnh chân dung + audio TTS giọng đọc kịch bản + hiệu ứng/subtitles).
8. **Phase 8 (Session Monitor & Analytics)**: Theo dõi chiến dịch và hiệu quả video.
