# AI KOC STUDIO — MASTER IMPLEMENTATION PLAN

> File Markdown được chuẩn hóa từ nội dung người dùng cung cấp.
> Mục tiêu: gom toàn bộ nội dung thành một tài liệu `.md` duy nhất, giữ nguyên chi tiết kỹ thuật, task, file path, command, prompt code, timeline và checklist.

- Ngày tạo: 2026-06-02
- Nguồn: `Pasted text(2).txt`
- Phạm vi nội dung: Phase 1 — KOC Core Identity, Frontend Phase 1, Tests, Phase 2 — KOC Visual Identity, Playwright automation, API, Worker, UI, Session Monitor, Tests.

---

Tôi đã đọc xong spec kỹ thuật. Đây là một dự án cực kỳ thú vị và có độ phức tạp cao. Để giúp bạn feed cho AI code hiệu quả nhất, tôi sẽ viết plan chi tiết nhất có thể, chia nhỏ từng micro-task.
Trước tiên, hãy xem sơ đồ tổng thể kiến trúc hệ thống:
Đây là Implementation Plan cực kỳ chi tiết cho Phase 1 — đủ để bạn feed trực tiếp cho AI code từng bước:

🏗

️ AI KOC STUDIO — MASTER IMPLEMENTATION PLAN

✅ TECH STACK FINAL (Đã chốt & giải thích lý do)
Backend
Layer | Công nghệ | Lý do chọn
--- | --- | ---
FrameworkFastAPI 0.111+Async native, auto OpenAPI docs, tích hợp Pydantic v2Task QueueCelery 5.3+Quản lý long-running Playwright tasks (1-3 phút)BrokerRedis 7+Nhanh, đơn giản, hỗ trợ Celery result backendORMSQLAlchemy 2.0 (async)Hỗ trợ asyncpg, type-safeDBPostgreSQL 16JSONB cho profile linh hoạt, UUID nativeAutomationPlaywright (Python async)Đáng tin cậy hơn Selenium, API đẹp hơnLLMGoogle Gemini 2.5 FlashJSON Mode output, nhanh, rẻTTSOmniVoice APITheo specAuthJWT + python-joseStateless, đơn giảnConfigPydantic-settingsEnv var managementMigrationAlembicSchema versioning
Frontend
Layer | Công nghệ | Lý do chọn
--- | --- | ---
FrameworkReact 18 + Vite 5 + TypeScriptSPA nhanh, DX tốtStateZustand 4Nhẹ, không boilerplate như ReduxFormsReact Hook Form + ZodValidation mạnh, type-safeUIShadcn/ui + Radix + TailwindCSSAccessible, customizableRoutingReact Router DOM v6API ClientTanStack Query v5Caching, polling, mutationsHTTPAxiosInterceptors cho JWTNotificationsSonnerToast đẹpIconsLucide React

📂 PROJECT STRUCTURE (Chi tiết tuyệt đối)
ai-koc-affiliate-tool/
│
├── backend/
│   ├── alembic/                          # DB migrations
│   │   ├── versions/
│   │   └── env.py
│   ├── app/
│   │   ├── main.py                       # FastAPI app factory, lifespan
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py                 # Pydantic-settings: DB_URL, REDIS_URL, API keys
│   │   │   ├── security.py               # JWT create/verify tokens
│   │   │   └── dependencies.py           # FastAPI Depends: get_db, get_current_user
│   │   ├── database.py                   # async engine, SessionLocal, Base
│   │   ├── celery_app.py                 # Celery instance config
│   │   └── koc_studio/
│   │       ├── __init__.py
│   │       ├── models/
│   │       │   ├── __init__.py
│   │       │   ├── koc_profile.py        # SQLAlchemy ORM model
│   │       │   └── schemas.py            # Pydantic v2 Request/Response schemas
│   │       ├── api/
│   │       │   ├── __init__.py
│   │       │   └── v1/
│   │       │       ├── __init__.py
│   │       │       ├── router.py         # include_router tất cả sub-routers
│   │       │       ├── koc_router.py     # CRUD /kocs
│   │       │       ├── visual_router.py  # Phase 2: trigger image gen
│   │       │       ├── voice_router.py   # Phase 3: TTS
│   │       │       ├── script_router.py  # Phase 4-5: Gemini orchestration
│   │       │       └── compliance_router.py # Phase 6
│   │       ├── services/
│   │       │   ├── __init__.py
│   │       │   ├── koc_service.py        # Business logic CRUD
│   │       │   ├── visual_prompt_service.py # Build prompt for Labs FX
│   │       │   ├── voice_service.py      # OmniVoice integration
│   │       │   ├── gemini_service.py     # Gemini API wrapper (JSON mode)
│   │       │   └── compliance_service.py # Script checking logic
│   │       ├── workers/
│   │       │   ├── __init__.py
│   │       │   ├── google_labs_worker.py # Celery task: Playwright → Labs FX
│   │       │   └── grok_worker.py        # Celery task: Playwright → Grok
│   │       └── prompts/
│   │           ├── visual_prompt.j2      # Jinja2: sinh prompt mô tả KOC
│   │           ├── speaking_style.j2     # Jinja2: phong cách nói
│   │           ├── sales_brain.j2        # Jinja2: tư duy bán hàng
│   │           └── compliance_check.j2   # Jinja2: kiểm tra nội dung
│   ├── scripts/
│   │   ├── auth_generator_google.py      # Chạy 1 lần: lưu session Google
│   │   └── auth_generator_grok.py        # Chạy 1 lần: lưu session Grok
│   ├── data/
│   │   └── kocs/                         # {koc_id}/assets/
│   ├── tests/
│   │   ├── unit/
│   │   │   ├── test_schemas.py
│   │   │   └── test_gemini_service.py
│   │   ├── integration/
│   │   │   └── test_koc_api.py
│   │   └── e2e/
│   │       └── test_readiness.py
│   ├── .env.example
│   ├── requirements.txt
│   └── docker-compose.yml
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── layout/
    │   │   │   ├── Sidebar.tsx
    │   │   │   └── Navbar.tsx
    │   │   └── ui/                       # Re-export Shadcn components
    │   ├── features/
    │   │   └── koc_studio/
    │   │       ├── components/
    │   │       │   ├── KOCProfileForm.tsx
    │   │       │   ├── VisualIdentityPanel.tsx
    │   │       │   ├── VoiceIdentityPanel.tsx
    │   │       │   ├── ComplianceEditor.tsx
    │   │       │   └── VideoPreviewPanel.tsx
    │   │       ├── hooks/
    │   │       │   ├── useKOCProfile.ts   # TanStack Query hooks
    │   │       │   ├── useTaskStatus.ts   # Polling Celery task
    │   │       │   └── useCompliance.ts
    │   │       └── pages/
    │   │           ├── KOCListPage.tsx
    │   │           ├── KOCCreatePage.tsx
    │   │           └── KOCDetailPage.tsx
    │   ├── store/
    │   │   └── kocStore.ts               # Zustand: draft KOC state
    │   ├── lib/
    │   │   ├── api.ts                    # Axios instance + interceptors
    │   │   └── utils.ts
    │   ├── types/
    │   │   └── koc.ts                    # TypeScript interfaces
    │   ├── App.tsx
    │   └── main.tsx
    ├── vite.config.ts
    ├── tailwind.config.ts
    └── tsconfig.json

🔴 PHASE 1 — KOC CORE IDENTITY (Micro-tasks cực chi tiết)

📌 TASK 1.1 — Khởi tạo môi trường Backend
File cần tạo: requirements.txt
fastapi==0.111.0
uvicorn[standard]==0.29.0
sqlalchemy[asyncio]==2.0.30
asyncpg==0.29.0
alembic==1.13.1
pydantic==2.7.1
pydantic-settings==2.2.1
celery==5.3.6
redis==5.0.4
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.9
httpx==0.27.0
google-generativeai==0.7.2
playwright==1.44.0
jinja2==3.1.4
pytest==8.2.0
pytest-asyncio==0.23.6
httpx==0.27.0
File cần tạo: docker-compose.yml
yamlversion: '3.9'
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: koc_studio
      POSTGRES_USER: koc_user
      POSTGRES_PASSWORD: koc_pass
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
  
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]

  backend:
    build: ./backend
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    volumes: [./backend:/app]
    ports: ["8000:8000"]
    env_file: [./backend/.env]
    depends_on: [db, redis]
  
  celery_worker:
    build: ./backend
    command: celery -A app.celery_app worker --loglevel=info --pool=prefork -c 2
    volumes: [./backend:/app]
    env_file: [./backend/.env]
    depends_on: [db, redis]

volumes:
  pgdata:
File cần tạo: backend/.env.example
DATABASE_URL=postgresql+asyncpg://koc_user:koc_pass@db:5432/koc_studio
REDIS_URL=redis://redis:6379/0
SECRET_KEY=your-super-secret-key-change-this
GEMINI_API_KEY=your-gemini-api-key
OMNIVOICE_API_KEY=your-omnivoice-api-key
STORAGE_BASE_PATH=/app/data/kocs
GOOGLE_SESSION_FILE=/app/scripts/storage_google.json
GROK_SESSION_FILE=/app/scripts/storage_grok.json

📌 TASK 1.2 — Config & Database Setup
File: backend/app/core/config.py
python# Prompt cho AI:
# Viết file config.py dùng Pydantic-settings v2.
# Class Settings phải đọc từ .env các fields:
#   - DATABASE_URL: str
#   - REDIS_URL: str
#   - SECRET_KEY: str
#   - GEMINI_API_KEY: str
#   - OMNIVOICE_API_KEY: str
#   - STORAGE_BASE_PATH: str = "/app/data/kocs"
#   - GOOGLE_SESSION_FILE: str
#   - GROK_SESSION_FILE: str
#   - ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
# Dùng model_config = SettingsConfigDict(env_file=".env", extra="ignore")
# Export singleton: settings = Settings()
File: backend/app/database.py
python# Prompt cho AI:
# Viết database.py với SQLAlchemy 2.0 async engine.
# Yêu cầu:
# 1. Tạo async engine từ settings.DATABASE_URL
# 2. Tạo AsyncSessionLocal với AsyncSession
# 3. Tạo Base = declarative_base()
# 4. Viết async generator get_db() dùng làm FastAPI Dependency:
#    async with AsyncSession(engine) as session:
#        yield session
# 5. Viết hàm create_tables() gọi Base.metadata.create_all()

📌 TASK 1.3 — SQLAlchemy Model: KOCProfile
File: backend/app/koc_studio/models/koc_profile.py
python# Prompt cho AI:
# Viết SQLAlchemy 2.0 ORM Model tên KOCProfile kế thừa từ Base.
# __tablename__ = "koc_profiles"
#
# Các columns:
#   id: UUID primary key, default=uuid4, server_default=text("gen_random_uuid()")
#   name: String(100), nullable=False
#   market: String(50), nullable=False  # VN, ID, TH, MY...
#   gender: String(20), nullable=False  # male, female, non-binary
#   age_range: String(20), nullable=False  # 18-24, 25-34, 35-44
#   main_niche: String(100), nullable=False  # beauty, tech, fashion, health...
#
#   # Dùng JSONB cho list
#   audience: JSONB, default=list  # ["gen-z", "millennial", "mothers"]
#   personality: JSONB, default=list  # ["bubbly", "authoritative", "relatable"]
#
#   expertise_level: String(20), default="intermediate"  # beginner/intermediate/expert
#   content_style: String(50), nullable=False  # review, tutorial, lifestyle, unboxing
#
#   # Phase status tracking
#   phase_status: JSONB, default=dict
#   # Sẽ có dạng: {"phase_1": "passed", "phase_2": "pending", ...}
#
#   # Asset paths
#   asset_paths: JSONB, default=dict
#   # {"koc_portrait": "data/kocs/xxx/assets/portrait.png", ...}
#
#   # Timestamps
#   created_at: DateTime với server_default=func.now()
#   updated_at: DateTime với onupdate=func.now()
#
# Import cần thiết: UUID, JSONB từ sqlalchemy.dialects.postgresql
# Thêm __repr__ method

📌 TASK 1.4 — Pydantic Schemas
File: backend/app/koc_studio/models/schemas.py
python# Prompt cho AI:
# Viết các Pydantic v2 schemas cho KOC Profile.
# 
# 1. Enums (dùng Python enum.Enum):
#    - MarketEnum: VN, ID, TH, MY, SG, PH
#    - GenderEnum: male, female, non_binary
#    - AgeRangeEnum: age_18_24, age_25_34, age_35_44, age_45_plus
#    - NicheEnum: beauty, tech, fashion, health, food, travel, finance, parenting, fitness
#    - ExpertiseLevelEnum: beginner, intermediate, expert
#    - ContentStyleEnum: review, tutorial, lifestyle, unboxing, comparison, storytelling
#
# 2. KOCProfileCreate (dùng cho POST request):
#    Tất cả fields bắt buộc. Validate:
#    - name: str, min_length=2, max_length=100
#    - audience: List[str], min_length=1, max_length=10
#    - personality: List[str], min_length=1, max_length=8
#    - Dùng @model_validator để check audience không được trống
#
# 3. KOCProfileUpdate (dùng cho PATCH - tất cả Optional):
#    Tất cả fields giống Create nhưng Optional[...]
#
# 4. KOCProfileResponse (dùng cho GET response):
#    Kế thừa từ KOCProfileCreate, thêm:
#    - id: UUID
#    - phase_status: dict
#    - asset_paths: dict
#    - created_at: datetime
#    - updated_at: Optional[datetime]
#    Dùng model_config = ConfigDict(from_attributes=True)
#
# 5. TaskStatusResponse:
#    - task_id: str
#    - status: str  # PENDING, STARTED, SUCCESS, FAILURE
#    - result: Optional[dict]
#    - error: Optional[str]
#
# 6. ReadinessCheckResponse:
#    - koc_id: UUID
#    - ready: bool
#    - missing_items: List[str]
#    - phase_status: dict
#    - status: str  # "ready_for_aff_video" hoặc "incomplete"

📌 TASK 1.5 — Service Layer: CRUD
File: backend/app/koc_studio/services/koc_service.py
python# Prompt cho AI:
# Viết KOCService class với các async methods sau.
# Tất cả methods nhận db: AsyncSession làm param.
#
# 1. async create_koc(db, data: KOCProfileCreate) -> KOCProfile:
#    - Tạo KOCProfile ORM object từ data.model_dump()
#    - Tạo thư mục storage: {STORAGE_BASE_PATH}/{koc_id}/assets/
#    - Set phase_status = {"phase_1": "passed", "phase_2": "pending", ...tới phase_8: "pending"}
#    - db.add(koc), await db.commit(), await db.refresh(koc)
#    - Return koc
#
# 2. async get_koc(db, koc_id: UUID) -> KOCProfile | None:
#    - Query by id, return None nếu không tìm thấy
#
# 3. async get_koc_or_404(db, koc_id: UUID) -> KOCProfile:
#    - Gọi get_koc, raise HTTPException(404) nếu None
#
# 4. async list_kocs(db, skip=0, limit=20) -> list[KOCProfile]:
#    - Trả về danh sách, order by created_at desc
#
# 5. async update_koc(db, koc_id: UUID, data: KOCProfileUpdate) -> KOCProfile:
#    - Lấy existing, update chỉ các fields không None
#    - Dùng data.model_dump(exclude_unset=True)
#    - commit và refresh
#
# 6. async delete_koc(db, koc_id: UUID) -> bool:
#    - Xóa record và thư mục data/kocs/{koc_id} nếu tồn tại
#    - Return True nếu xóa thành công
#
# 7. async update_phase_status(db, koc_id, phase: str, status: str) -> KOCProfile:
#    - Cập nhật koc.phase_status[phase] = status
#    - Dùng flag_modified(koc, "phase_status") để SQLAlchemy detect JSONB change
#
# 8. async check_readiness(db, koc_id: UUID) -> ReadinessCheckResponse:
#    - Kiểm tra phase_status tất cả phases có "passed" không
#    - Kiểm tra file vật lý: portrait.png, sample_voice.mp3, koc_test_video.mp4
#    - Trả về ReadinessCheckResponse

📌 TASK 1.6 — API Router: KOC CRUD
File: backend/app/koc_studio/api/v1/koc_router.py
python# Prompt cho AI:
# Viết FastAPI router cho KOC CRUD.
# prefix="/kocs", tags=["KOC Studio"]
#
# Endpoints cần viết:
#
# POST /kocs/
#   - Body: KOCProfileCreate
#   - Response: KOCProfileResponse, status_code=201
#   - Gọi koc_service.create_koc()
#   - Return JSONResponse với header Location: /api/v1/kocs/{id}
#
# GET /kocs/
#   - Query params: skip: int = 0, limit: int = 20
#   - Response: List[KOCProfileResponse]
#
# GET /kocs/{koc_id}
#   - Path param: koc_id: UUID
#   - Response: KOCProfileResponse
#   - Raise 404 nếu không tìm thấy
#
# PATCH /kocs/{koc_id}
#   - Body: KOCProfileUpdate
#   - Response: KOCProfileResponse
#
# DELETE /kocs/{koc_id}
#   - Response: {"message": "KOC deleted successfully"}
#   - status_code=200
#
# GET /kocs/{koc_id}/readiness-check
#   - Response: ReadinessCheckResponse
#   - Gọi koc_service.check_readiness()
#
# Tất cả endpoints dùng: db: AsyncSession = Depends(get_db)
# Wrap tất cả trong try/except, raise HTTPException phù hợp

📌 TASK 1.7 — FastAPI App Factory
File: backend/app/main.py
python# Prompt cho AI:
# Viết FastAPI app factory hoàn chỉnh.
#
# 1. Dùng lifespan context manager (không dùng on_event deprecated):
#    async with lifespan(app):
#      - Startup: gọi create_tables(), log "Database ready"
#      - Shutdown: log "Shutting down"
#
# 2. Khởi tạo app = FastAPI(
#      title="AI KOC Studio API",
#      version="1.0.0",
#      lifespan=lifespan
#    )
#
# 3. Add CORSMiddleware:
#    allow_origins=["http://localhost:5173"]  # Vite dev server
#    allow_methods=["*"]
#    allow_headers=["*"]
#    allow_credentials=True
#
# 4. Include router:
#    app.include_router(koc_router, prefix="/api/v1")
#
# 5. Health check endpoint:
#    GET /health -> {"status": "ok", "version": "1.0.0"}
#
# 6. Custom exception handler cho RequestValidationError:
#    Trả về 422 với format:
#    {"detail": "Validation error", "errors": [...formatted errors...]}

📌 TASK 1.8 — Alembic Migration
bash# Prompt cho AI — viết các commands và files:
#
# 1. Init Alembic:
#    alembic init alembic
#
# 2. Sửa alembic/env.py:
#    - Import Base từ app.database
#    - Import tất cả models để Alembic biết
#    - Config target_metadata = Base.metadata
#    - Dùng asyncio run_sync cho async engine
#    (Viết toàn bộ nội dung file env.py đúng chuẩn async)
#
# 3. Tạo migration đầu tiên:
#    alembic revision --autogenerate -m "create_koc_profiles_table"
#
# 4. Apply migration:
#    alembic upgrade head
#
# Hướng dẫn AI viết toàn bộ nội dung alembic/env.py
# đúng chuẩn SQLAlchemy 2.0 async + Alembic

📌 TASK 1.9 — Celery App Config
File: backend/app/celery_app.py
python# Prompt cho AI:
# Viết Celery app configuration.
#
# celery_app = Celery(
#     "koc_studio",
#     broker=settings.REDIS_URL,
#     backend=settings.REDIS_URL,
# )
#
# celery_app.conf.update(
#     task_serializer="json",
#     result_serializer="json",
#     accept_content=["json"],
#     timezone="Asia/Ho_Chi_Minh",
#     task_track_started=True,
#     task_acks_late=True,
#     worker_prefetch_multiplier=1,  # Quan trọng: Playwright tasks chạy lâu
#     task_routes={
#         "app.koc_studio.workers.google_labs_worker.*": {"queue": "playwright"},
#         "app.koc_studio.workers.grok_worker.*": {"queue": "playwright"},
#         "app.koc_studio.workers.*": {"queue": "default"},
#     },
# )
#
# celery_app.autodiscover_tasks(["app.koc_studio.workers"])

🖥

️ PHASE 1 FRONTEND — Micro-tasks chi tiết

📌 TASK FE-1.1 — Khởi tạo Vite Project
bash# Prompt cho AI — liệt kê commands:
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install

# Dependencies chính:
npm install @tanstack/react-query axios zustand react-hook-form zod
npm install react-router-dom lucide-react sonner
npm install @radix-ui/react-dialog @radix-ui/react-select @radix-ui/react-label
npm install -D tailwindcss postcss autoprefixer
npm install -D @types/node

# Init Tailwind:
npx tailwindcss init -p

# Cài Shadcn:
npx shadcn-ui@latest init
# Chọn: TypeScript, Default style, Default base color, src/components/ui

📌 TASK FE-1.2 — TypeScript Types
File: frontend/src/types/koc.ts
typescript// Prompt cho AI:
// Viết TypeScript interfaces và enums phản ánh đúng backend schemas.
//
// export enum Market { VN = "VN", ID = "ID", TH = "TH", MY = "MY", SG = "SG", PH = "PH" }
// export enum Gender { MALE = "male", FEMALE = "female", NON_BINARY = "non_binary" }
// export enum AgeRange { ... }
// export enum Niche { BEAUTY="beauty", TECH="tech", FASHION="fashion", ... }
// export enum ExpertiseLevel { ... }
// export enum ContentStyle { ... }
//
// export interface KOCProfileCreate { ... tất cả fields }
// export interface KOCProfileResponse extends KOCProfileCreate {
//   id: string
//   phase_status: Record<string, string>
//   asset_paths: Record<string, string>
//   created_at: string
//   updated_at: string | null
// }
// export interface TaskStatusResponse { task_id, status, result, error }
// export interface ReadinessCheckResponse { koc_id, ready, missing_items, phase_status, status }
// export interface ApiError { detail: string; errors?: Array<{loc, msg, type}> }

📌 TASK FE-1.3 — API Client + Query Hooks
File: frontend/src/lib/api.ts
typescript// Prompt cho AI:
// Tạo Axios instance với:
// - baseURL: import.meta.env.VITE_API_URL || "http://localhost:8001"
// - timeout: 30000
// - headers: { "Content-Type": "application/json" }
// - Request interceptor: thêm Authorization header từ localStorage token
// - Response interceptor: handle 401 (redirect to login), extract error message
//
// Export các API functions:
// kocApi = {
//   create: (data: KOCProfileCreate) => axios.post<KOCProfileResponse>('/api/v1/kocs/', data)
//   list: (params?: {skip?, limit?}) => axios.get<KOCProfileResponse[]>('/api/v1/kocs/', {params})
//   get: (id: string) => axios.get<KOCProfileResponse>(`/api/v1/kocs/${id}`)
//   update: (id: string, data: Partial<KOCProfileCreate>) => axios.patch(...)
//   delete: (id: string) => axios.delete(...)
//   checkReadiness: (id: string) => axios.get<ReadinessCheckResponse>(...)
// }
File: frontend/src/features/koc_studio/hooks/useKOCProfile.ts
typescript// Prompt cho AI:
// Viết TanStack Query v5 hooks:
//
// useKOCList(params?) — useQuery: fetch list, staleTime: 30s
//
// useKOCDetail(id: string) — useQuery: fetch single KOC
//   - enabled: !!id
//   - staleTime: 60s
//
// useCreateKOC() — useMutation:
//   - onSuccess: invalidate ['kocs'] query, toast success, navigate to /kocs/{id}
//   - onError: toast error với error message
//
// useUpdateKOC(id: string) — useMutation: onSuccess invalidate ['kocs', id]
//
// useDeleteKOC() — useMutation: onSuccess navigate to /kocs, invalidate list
//
// useReadinessCheck(id: string, enabled: boolean) — useQuery với refetchInterval: 5000

📌 TASK FE-1.4 — Zustand Store
File: frontend/src/store/kocStore.ts
typescript// Prompt cho AI:
// Viết Zustand store quản lý draft state khi tạo KOC mới.
// 
// interface KOCDraftState {
//   draft: Partial<KOCProfileCreate>
//   currentStep: number  // 0-based, tương ứng 8 phases
//   isSubmitting: boolean
//   
//   // Actions:
//   setDraftField: (key: keyof KOCProfileCreate, value: any) => void
//   setDraft: (data: Partial<KOCProfileCreate>) => void
//   resetDraft: () => void
//   setStep: (step: number) => void
//   nextStep: () => void
//   prevStep: () => void
//   setSubmitting: (val: boolean) => void
// }
//
// Dùng devtools middleware để debug dễ hơn
// Persist draft vào localStorage (persist middleware)
// Key: "koc-studio-draft"

📌 TASK FE-1.5 — KOC Profile Form Component
File: frontend/src/features/koc_studio/components/KOCProfileForm.tsx
typescript// Prompt cho AI:
// Viết React component KOCProfileForm hoàn chỉnh.
//
// Form fields (dùng React Hook Form + Zod validation):
//
// 1. name — TextInput, placeholder "VD: Chi Pu Official, Beauty By Linh"
//    Validate: required, min 2 chars, max 100 chars
//
// 2. market — Select (Shadcn Select component)
//    Options: VN (🇻🇳 Việt Nam), ID (🇮🇩 Indonesia), TH (🇹🇭 Thái Lan)...
//
// 3. gender — RadioGroup dạng card
//    Options với icons: Nam / Nữ / Khác
//
// 4. age_range — RadioGroup dạng pill buttons
//    Options: 18-24, 25-34, 35-44, 45+
//
// 5. main_niche — Grid của card buttons (có icon emoji)
//    Ví dụ: 💄 Beauty, 📱 Tech, 👗 Fashion, 🏥 Health...
//    Selected = có border primary color
//
// 6. audience — MultiSelect tags input
//    User gõ tag rồi nhấn Enter để thêm
//    Hiển thị tags dạng badges với nút X để xóa
//    Gợi ý: ["gen-z", "millennial", "mothers", "students", "professionals"]
//
// 7. personality — MultiSelect tương tự audience
//    Gợi ý: ["bubbly", "authoritative", "relatable", "funny", "informative"]
//
// 8. expertise_level — Slider với 3 điểm (beginner/intermediate/expert)
//
// 9. content_style — Select dropdown
//
// Submit button: "Lưu Hồ Sơ KOC →"
// Loading state: Spinner + "Đang lưu..."
// Error state: Toast notification từ Sonner
//
// Lưu dữ liệu vào Zustand store onChange (real-time sync)
// onSubmit: gọi useCreateKOC mutation

📌 TASK FE-1.6 — Pages & Routing
File: frontend/src/App.tsx
typescript// Prompt cho AI:
// Setup React Router DOM v6 với routes:
// "/" -> redirect to "/kocs"
// "/kocs" -> KOCListPage
// "/kocs/new" -> KOCCreatePage
// "/kocs/:id" -> KOCDetailPage
//
// Wrap với:
// - QueryClientProvider (TanStack Query)
// - Toaster (Sonner)
// - BrowserRouter
//
// Layout chung: Sidebar bên trái (240px) + main content bên phải
File: frontend/src/features/koc_studio/pages/KOCListPage.tsx
typescript// Prompt cho AI:
// Trang danh sách KOC với:
// - Header: "KOC Studio" + Button "Tạo KOC Mới +"
// - Loading skeleton (3 placeholder cards)
// - Grid 3 cột: mỗi KOCCard hiển thị name, niche, market, phase completion %
// - Phase completion: đếm số phases có status "passed" / tổng phases * 100
// - Click card -> navigate to /kocs/{id}
// - Empty state: icon + "Chưa có KOC nào. Tạo KOC đầu tiên của bạn!"

📌 TASK 1.10 — Unit Tests (Backend)
File: backend/tests/unit/test_schemas.py
python# Prompt cho AI:
# Viết pytest test cases cho Pydantic schemas.
#
# Test 1: test_create_koc_valid_data
#   - Tạo KOCProfileCreate với đầy đủ data hợp lệ
#   - Assert không raise exception
#
# Test 2: test_create_koc_missing_name
#   - Tạo KOCProfileCreate thiếu field "name"
#   - Assert raises ValidationError
#   - Assert error location là ["name"]
#
# Test 3: test_create_koc_missing_main_niche
#   - Tương tự với main_niche
#
# Test 4: test_create_koc_empty_audience
#   - audience = []
#   - Assert raises ValidationError (min_length=1)
#
# Test 5: test_name_too_short
#   - name = "A" (1 char)
#   - Assert raises ValidationError
#
# Test 6: test_update_schema_all_optional
#   - KOCProfileUpdate() không args
#   - Assert không raise exception (tất cả fields Optional)
#
# Test 7: test_invalid_market_enum
#   - market = "INVALID"
#   - Assert raises ValidationError
File: backend/tests/integration/test_koc_api.py
python# Prompt cho AI:
# Viết pytest-asyncio integration tests dùng httpx.AsyncClient.
#
# Setup: dùng pytest fixture tạo test database in-memory hoặc
# dùng database URL riêng cho test (TEST_DATABASE_URL)
#
# Test 1: test_create_koc_success (201)
#   - POST /api/v1/kocs/ với valid data
#   - Assert status 201
#   - Assert response có field "id" (UUID)
#   - Assert response "name" == input name
#   - Assert phase_status["phase_1"] == "passed"
#
# Test 2: test_create_koc_validation_error (422)
#   - POST với thiếu "name"
#   - Assert status 422
#
# Test 3: test_get_koc_not_found (404)
#   - GET /api/v1/kocs/00000000-0000-0000-0000-000000000000
#   - Assert status 404
#
# Test 4: test_full_crud_lifecycle
#   - POST -> GET -> PATCH -> GET (verify update) -> DELETE -> GET (404)
#   - Assert koc_id consistent qua tất cả calls
#
# Test 5: test_readiness_check_incomplete
#   - Tạo KOC mới (chỉ Phase 1 done)
#   - GET /readiness-check
#   - Assert ready == False
#   - Assert "koc_test_video.mp4" trong missing_items

🗓

️ TIMELINE THỰC HIỆN PHASE 1
Task | Ước tính | Phụ thuộc
--- | --- | ---
1.1 Setup môi trường1h—1.2 Config & DB30m1.11.3 SQLAlchemy Model45m1.21.4 Pydantic Schemas45m1.31.5 Service Layer1.5h1.3, 1.41.6 API Router1h1.51.7 FastAPI App30m1.61.8 Alembic Migration30m1.71.9 Celery Config20m1.7FE-1.1 Vite Setup30m—FE-1.2 Types30m1.4FE-1.3 API Client45mFE-1.2FE-1.4 Zustand Store30mFE-1.2FE-1.5 Form Component2hFE-1.3, FE-1.4FE-1.6 Pages1hFE-1.51.10 Unit Tests1.5h1.4, 1.5, 1.6Tổng~13h

💡 CÁCH FEED CHO AI CODE HIỆU QUẢ NHẤT
Thứ tự feed từng task:

Feed Task 1.1 → chạy docker-compose up verify được
Feed Task 1.2 + 1.3 cùng lúc (liên quan chặt)
Feed Task 1.4 → verify bằng cách import thử
Feed Task 1.5 → đây là core logic, cần kỹ nhất
Feed Task 1.6 + 1.7 cùng lúc
Feed Task 1.8 → chạy migration verify bảng tạo được
Song song: Feed FE-1.1 → FE-1.2 → FE-1.3 → FE-1.4
Feed FE-1.5 (Form) → đây là task nặng nhất phía FE
Feed FE-1.6 sau cùng
Feed tests sau khi backend chạy được

Nguyên tắc vàng khi prompt AI:

Luôn kèm theo: "Viết code hoàn chỉnh, không viết vắn tắt, không dùng # TODO, không dùng ..., mọi function phải có implementation đầy đủ."

Bạn muốn tôi đi sâu hơn vào Phase 2 (Playwright → Google Labs FX) hay Phase 6 (Compliance Guard) tiếp theo không? Đó là 2 phase kỹ thuật khó nhất trong toàn bộ dự án.

## Người dùng yêu cầu

> đi sâu vào phase 2 trước


## Nội dung phản hồi Phase 2

 Phase 2 là phần phức tạp và rủi ro nhất trong toàn bộ dự án vì nó phụ thuộc vào Playwright automation trên UI bên thứ 3.Phase 2 là phần phức tạp và rủi ro nhất trong toàn bộ dự án vì nó phụ thuộc vào Playwright automation trên UI bên thứ 3. Dưới đây là sơ đồ luồng toàn bộ Phase 2 trước khi đi vào chi tiết:

🤖 PHASE 2 — KOC VISUAL IDENTITY (Plan siêu chi tiết)

⚠

️ RỦI RO CẦN HIỂU TRƯỚC KHI CODE
Phase này có 3 điểm chết tiềm ẩn bạn phải xử lý ngay từ đầu:

Google chặn automation — Labs FX dùng Cloudflare Bot Detection. Nếu dùng Playwright headless thuần, xác suất bị block rất cao. Phải fake browser fingerprint.
Session hết hạn — Cookie Google expire sau 7-30 ngày. Cần cơ chế phát hiện và alert tự động.
UI thay đổi bất ngờ — Google Labs FX đang beta, selector có thể đổi bất cứ lúc. Cần fallback selector strategy.


📌 TASK 2.0 — Auth Session Generator (Chạy thủ công 1 lần)
File: backend/scripts/auth_generator_google.py
python# Prompt cho AI:
# Viết script Python standalone chạy thủ công để tạo Google session.
# Script này KHÔNG phải Celery task — chạy bằng: python scripts/auth_generator_google.py
#
# Workflow:
# 1. Dùng playwright async API, khởi tạo browser HEADED (headful=True) để người dùng thấy UI
# 2. Tạo browser context với các args chống fingerprint:
#    args=[
#        "--disable-blink-features=AutomationControlled",
#        "--no-sandbox",
#        "--disable-dev-shm-usage",
#        "--disable-extensions",
#        "--disable-plugins",
#    ]
#    ignore_default_args=["--enable-automation"]  # CỰC KỲ QUAN TRỌNG
#
# 3. Set user_agent thật từ Chrome mới nhất:
#    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
#
# 4. Set viewport: {"width": 1366, "height": 768}
#
# 5. Thực thi JS để xóa dấu hiệu automation:
#    await page.add_init_script("""
#        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
#        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
#        window.chrome = { runtime: {} };
#    """)
#
# 6. Navigate tới https://accounts.google.com
# 7. Print ra console: "Hãy đăng nhập Google trong cửa sổ vừa mở. Nhấn Enter khi xong..."
# 8. input() — chờ user nhấn Enter sau khi đăng nhập xong thủ công
#
# 9. Verify: navigate tới https://labs.google/fx/vi/tools/flow
#    Kiểm tra URL không bị redirect về trang login
#    Nếu bị redirect: print "Đăng nhập chưa thành công, thử lại"
#    Nếu OK: print "Đăng nhập thành công!"
#
# 10. Lưu storage state:
#     await context.storage_state(path="scripts/storage_google.json")
#     print(f"Session đã lưu vào scripts/storage_google.json")
#
# 11. Đóng browser
#
# Thêm argparse: --output-path để custom path lưu file
# Thêm logging đầy đủ với timestamp

📌 TASK 2.1 — Jinja2 Prompt Template
File: backend/app/koc_studio/prompts/visual_prompt.j2
jinja{# Prompt cho AI: viết Jinja2 template này #}
You are an expert AI art director specializing in creating photorealistic virtual influencer portraits for Southeast Asian social media.

Generate a highly detailed image generation prompt for Google Labs FX (Flow) to create a KOC (Key Opinion Consumer) portrait with these exact specifications:

**Subject Profile:**
- Name concept: {{ koc.name }}
- Gender: {{ koc.gender }}
- Age range: {{ koc.age_range | replace("age_", "") | replace("_", "-") }} years old
- Market/Nationality: {{ market_map[koc.market] }}
- Content niche: {{ koc.main_niche }}
- Personality traits: {{ koc.personality | join(", ") }}
- Content style: {{ koc.content_style }}

**Output Prompt Requirements:**
Create a prompt that specifies:
1. Physical appearance consistent with {{ market_map[koc.market] }} ethnicity
2. Appropriate age for {{ koc.age_range }}
3. Styling that reflects {{ koc.main_niche }} niche (e.g., beauty = makeup, tech = clean modern look)
4. Background appropriate for social media content creation
5. Lighting: professional studio or lifestyle setting
6. Camera angle: medium shot or close-up portrait
7. Expression: confident, approachable, matching {{ koc.personality | first }} personality
8. Technical specs: 4K, photorealistic, high detail, professional photography

Output ONLY the image generation prompt text, no explanations.
The prompt must be in English, under 400 words, optimized for text-to-image AI models.
File: backend/app/koc_studio/services/visual_prompt_service.py
python# Prompt cho AI:
# Viết VisualPromptService class.
#
# MARKET_MAP = {
#     "VN": "Vietnamese",
#     "ID": "Indonesian",
#     "TH": "Thai",
#     "MY": "Malaysian",
#     "SG": "Singaporean",
#     "PH": "Filipino"
# }
#
# class VisualPromptService:
#
#     def __init__(self):
#         self.gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
#         self.jinja_env = Environment(loader=FileSystemLoader("app/koc_studio/prompts"))
#
#     async def generate_visual_prompt(self, koc: KOCProfile) -> str:
#         """
#         Nhận KOCProfile, render Jinja2 template,
#         gửi tới Gemini 2.5 Flash để sinh visual prompt text.
#         Return string prompt text.
#         """
#         # 1. Render template
#         template = self.jinja_env.get_template("visual_prompt.j2")
#         meta_prompt = template.render(koc=koc, market_map=MARKET_MAP)
#
#         # 2. Gọi Gemini — KHÔNG dùng JSON mode ở đây vì output là text thuần
#         response = self.gemini_client.models.generate_content(
#             model="gemini-2.5-flash",
#             contents=meta_prompt,
#             config=GenerateContentConfig(
#                 temperature=0.8,    # Cao hơn bình thường để creative hơn
#                 max_output_tokens=600,
#             )
#         )
#
#         prompt_text = response.text.strip()
#
#         # 3. Validate: phải có ít nhất 50 chars, không có markdown
#         if len(prompt_text) < 50:
#             raise ValueError(f"Gemini trả prompt quá ngắn: {prompt_text}")
#         prompt_text = prompt_text.replace("```", "").strip()
#
#         # 4. Log prompt để debug
#         logger.info(f"Generated visual prompt for KOC {koc.id}: {prompt_text[:100]}...")
#
#         return prompt_text
#
#     async def generate_batch_prompts(self, koc: KOCProfile, count: int = 4) -> list[str]:
#         """
#         Sinh nhiều variations của prompt để tạo nhiều ảnh khác nhau.
#         Gọi generate_visual_prompt() count lần với temperature khác nhau.
#         """
#         prompts = []
#         temperatures = [0.7, 0.85, 0.95, 1.0]
#         for i in range(count):
#             # Thêm variation hint vào cuối meta_prompt
#             variation_hint = f"\n\nCreate variation #{i+1}: {'focus on facial features' if i==0 else 'full upper body shot' if i==1 else 'lifestyle background' if i==2 else 'professional studio setup'}"
#             # ... gọi API với temperature tương ứng
#             prompts.append(prompt_text)
#         return prompts

📌 TASK 2.2 — Celery Task + FastAPI Endpoint
File: backend/app/koc_studio/api/v1/visual_router.py
python# Prompt cho AI:
# Viết FastAPI router cho visual generation.
# prefix="/visual", tags=["Visual Identity"]
#
# Model Pydantic cần thêm vào schemas.py trước:
#
# class GenerateVisualRequest(BaseModel):
#     count: int = Field(default=4, ge=1, le=8)  # Số ảnh muốn sinh
#     style_hint: Optional[str] = None  # Gợi ý thêm từ user
#
# class GenerateVisualResponse(BaseModel):
#     task_id: str
#     koc_id: UUID
#     message: str
#     estimated_time_seconds: int  # Ước tính 90-180s
#
# class SelectMainVisualRequest(BaseModel):
#     selected_filename: str  # Tên file user chọn làm ảnh chính
#
# ENDPOINTS:
#
# POST /visual/{koc_id}/generate
#   - Validate koc tồn tại (gọi get_koc_or_404)
#   - Gọi visual_prompt_service.generate_batch_prompts() -> list[str]
#   - Dispatch Celery task: generate_koc_visuals.delay(str(koc.id), prompts, body.count)
#   - Return GenerateVisualResponse với task_id
#   - CỰC KỲ QUAN TRỌNG: Endpoint này phải return NGAY LẬP TỨC (non-blocking)
#     Không await Celery task
#
# GET /visual/{koc_id}/status/{task_id}
#   - Import celery_app.AsyncResult
#   - result = celery_app.AsyncResult(task_id)
#   - Return TaskStatusResponse với:
#     status: result.state  # PENDING/STARTED/SUCCESS/FAILURE
#     result: result.result nếu SUCCESS (dict chứa file paths)
#     error: str(result.result) nếu FAILURE
#
# GET /visual/{koc_id}/assets
#   - Đọc thư mục data/kocs/{koc_id}/assets/
#   - List tất cả file *.png
#   - Return list[dict] với filename, url, size, created_at
#   - url format: /api/v1/visual/{koc_id}/assets/{filename}
#
# GET /visual/{koc_id}/assets/{filename}
#   - Serve file ảnh trực tiếp dùng FileResponse
#   - Validate filename không chứa "../" (path traversal prevention)
#   - Return FileResponse(path, media_type="image/png")
#
# POST /visual/{koc_id}/select-main
#   - Body: SelectMainVisualRequest
#   - Update koc.asset_paths["main_koc_reference"] = filename
#   - Update phase_status["phase_2"] = "passed"
#   - Return updated KOCProfileResponse
File: backend/app/koc_studio/workers/google_labs_worker.py
python# Prompt cho AI:
# Đây là file quan trọng nhất và phức tạp nhất của Phase 2.
# Viết Celery task hoàn chỉnh với Playwright async.
#
# QUAN TRỌNG: Celery không support asyncio native.
# Phải dùng pattern: asyncio.run() bên trong sync Celery task.
#
# STRUCTURE:
#
# from app.celery_app import celery_app
# import asyncio
# from playwright.async_api import async_playwright
#
# @celery_app.task(
#     bind=True,
#     max_retries=3,
#     default_retry_delay=30,
#     name="workers.google_labs_worker.generate_koc_visuals"
# )
# def generate_koc_visuals(self, koc_id: str, prompts: list[str], count: int):
#     """Sync wrapper để Celery gọi được asyncio code"""
#     try:
#         result = asyncio.run(_async_generate_koc_visuals(self, koc_id, prompts, count))
#         return result
#     except Exception as exc:
#         raise self.retry(exc=exc)
#
#
# async def _async_generate_koc_visuals(task, koc_id: str, prompts: list[str], count: int) -> dict:
#     """Async implementation thực sự"""
#
#     session_file = settings.GOOGLE_SESSION_FILE
#     output_dir = Path(settings.STORAGE_BASE_PATH) / koc_id / "assets"
#     output_dir.mkdir(parents=True, exist_ok=True)
#
#     saved_files = []
#
#     async with async_playwright() as p:
#         # BƯỚC 1: Khởi tạo browser với anti-detection settings
#         browser = await p.chromium.launch(
#             headless=True,  # True cho production, False để debug
#             args=[
#                 "--disable-blink-features=AutomationControlled",
#                 "--no-sandbox",
#                 "--disable-setuid-sandbox",
#                 "--disable-dev-shm-usage",
#                 "--disable-accelerated-2d-canvas",
#                 "--no-first-run",
#                 "--no-zygote",
#                 "--disable-gpu",
#                 "--window-size=1366,768",
#             ]
#         )
#
#         # BƯỚC 2: Load session từ file JSON đã lưu trước
#         if not Path(session_file).exists():
#             raise FileNotFoundError(
#                 f"Session file không tồn tại: {session_file}. "
#                 "Hãy chạy scripts/auth_generator_google.py trước."
#             )
#
#         context = await browser.new_context(
#             storage_state=session_file,
#             user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
#             viewport={"width": 1366, "height": 768},
#             locale="vi-VN",
#             timezone_id="Asia/Ho_Chi_Minh",
#         )
#
#         # BƯỚC 3: Inject anti-detection script vào MỌI page mới
#         await context.add_init_script("""
#             Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
#             Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
#             Object.defineProperty(navigator, 'languages', { get: () => ['vi-VN', 'vi', 'en-US'] });
#             window.chrome = { runtime: {}, loadTimes: function(){}, csi: function(){} };
#             Object.defineProperty(navigator, 'permissions', {
#                 query: (p) => Promise.resolve({ state: p.name === 'notifications' ? 'denied' : 'granted' })
#             });
#         """)
#
#         page = await context.new_page()
#
#         # BƯỚC 4: Navigate tới Google Labs FX Flow
#         TARGET_URL = "https://labs.google/fx/vi/tools/flow"
#         await page.goto(TARGET_URL, wait_until="networkidle", timeout=30000)
#
#         # BƯỚC 5: Kiểm tra có bị redirect về login không
#         current_url = page.url
#         if "accounts.google.com" in current_url or "signin" in current_url:
#             raise SessionExpiredError(
#                 "Google session đã hết hạn. Chạy lại auth_generator_google.py"
#             )
#
#         # BƯỚC 6: Xử lý từng prompt
#         for i, prompt_text in enumerate(prompts[:count]):
#             logger.info(f"Processing prompt {i+1}/{count} for KOC {koc_id}")
#
#             try:
#                 file_path = await _generate_single_image(
#                     page, prompt_text, output_dir, koc_id, i
#                 )
#                 saved_files.append(str(file_path))
#
#                 # Đợi 3s giữa các lần generate để tránh rate limit
#                 if i < count - 1:
#                     await asyncio.sleep(3)
#
#             except Exception as e:
#                 logger.error(f"Lỗi generate ảnh {i+1}: {e}")
#                 # Tiếp tục với prompt tiếp theo, không dừng toàn bộ task
#                 continue
#
#         await browser.close()
#
#     if not saved_files:
#         raise RuntimeError("Không có ảnh nào được tạo thành công")
#
#     # BƯỚC 7: Cập nhật DB (dùng sync SQLAlchemy cho Celery)
#     _update_koc_phase_status_sync(koc_id, saved_files)
#
#     return {
#         "koc_id": koc_id,
#         "saved_files": saved_files,
#         "count": len(saved_files),
#         "status": "success"
#     }

📌 TASK 2.3 — Core Playwright: _generate_single_image()
Đây là hàm khó nhất — cần xử lý UI Labs FX thực tế:
python# Prompt cho AI:
# Viết hàm async _generate_single_image() hoàn chỉnh.
# Đây là phần cần nhiều defensive programming nhất.
#
# async def _generate_single_image(
#     page: Page,
#     prompt_text: str,
#     output_dir: Path,
#     koc_id: str,
#     index: int
# ) -> Path:
#
#     # STRATEGY 1: Tìm textarea/input nhận prompt
#     # Labs FX Flow có ô nhập prompt. Thử nhiều selectors theo thứ tự ưu tiên:
#     PROMPT_SELECTORS = [
#         "textarea[placeholder*='prompt']",
#         "textarea[placeholder*='Describe']",
#         "textarea[aria-label*='prompt']",
#         "[data-testid='prompt-input']",
#         "div[contenteditable='true']",
#         "textarea",  # fallback: lấy textarea đầu tiên
#     ]
#
#     prompt_input = None
#     for selector in PROMPT_SELECTORS:
#         try:
#             element = await page.wait_for_selector(selector, timeout=5000)
#             if element:
#                 prompt_input = element
#                 logger.info(f"Tìm thấy prompt input với selector: {selector}")
#                 break
#         except:
#             continue
#
#     if not prompt_input:
#         # Screenshot để debug
#         debug_path = output_dir / f"debug_no_input_{index}.png"
#         await page.screenshot(path=str(debug_path))
#         raise ElementNotFoundError(f"Không tìm thấy prompt input. Screenshot: {debug_path}")
#
#     # Clear và nhập prompt
#     await prompt_input.click()
#     await prompt_input.fill("")  # Clear trước
#     await asyncio.sleep(0.5)
#     await prompt_input.type(prompt_text, delay=30)  # Typing delay giống người thật
#     await asyncio.sleep(1)
#
#     # STRATEGY 2: Tìm nút Generate/Create
#     GENERATE_BUTTON_SELECTORS = [
#         "button[aria-label*='Generate']",
#         "button[aria-label*='Create']",
#         "button:has-text('Generate')",
#         "button:has-text('Tạo')",
#         "button:has-text('Create')",
#         "[data-testid='generate-button']",
#         "button[type='submit']",
#     ]
#
#     generate_btn = None
#     for selector in GENERATE_BUTTON_SELECTORS:
#         try:
#             btn = await page.wait_for_selector(selector, timeout=3000)
#             if btn and await btn.is_enabled():
#                 generate_btn = btn
#                 break
#         except:
#             continue
#
#     if not generate_btn:
#         await page.keyboard.press("Enter")  # Last resort: Enter key
#         logger.warning("Không tìm thấy Generate button, dùng Enter key")
#     else:
#         await generate_btn.click()
#
#     # STRATEGY 3: Đợi ảnh xuất hiện (phần QUAN TRỌNG nhất)
#     # Labs FX mất 20-60s để generate. Cần wait đúng element.
#     IMAGE_RESULT_SELECTORS = [
#         "img[alt*='generated']",
#         "img[src*='blob:']",
#         "[data-testid='generated-image'] img",
#         ".generated-image img",
#         "figure img",
#         "img[width][height]",  # img có kích thước explicit
#     ]
#
#     result_img = None
#     for selector in IMAGE_RESULT_SELECTORS:
#         try:
#             # Timeout 90s cho generation
#             element = await page.wait_for_selector(
#                 selector,
#                 timeout=90000,
#                 state="visible"
#             )
#             if element:
#                 # Verify src hợp lệ (không phải placeholder/icon)
#                 src = await element.get_attribute("src")
#                 if src and len(src) > 50:  # URL thật vs icon ngắn
#                     result_img = element
#                     break
#         except TimeoutError:
#             continue
#
#     if not result_img:
#         raise TimeoutError(f"Ảnh không xuất hiện sau 90s với prompt: {prompt_text[:50]}...")
#
#     # STRATEGY 4: Download ảnh
#     # Có 2 cách: download qua URL hoặc screenshot element
#
#     output_filename = f"portrait_{index+1}_{int(time.time())}.png"
#     output_path = output_dir / output_filename
#
#     try:
#         # Cách 1: Lấy src URL và download bằng page.request
#         img_src = await result_img.get_attribute("src")
#
#         if img_src.startswith("blob:"):
#             # Blob URL: phải convert sang base64 bằng JS
#             img_base64 = await page.evaluate("""
#                 async (blobUrl) => {
#                     const response = await fetch(blobUrl);
#                     const blob = await response.blob();
#                     return new Promise((resolve) => {
#                         const reader = new FileReader();
#                         reader.onloadend = () => resolve(reader.result);
#                         reader.readAsDataURL(blob);
#                     });
#                 }
#             """, img_src)
#             # Parse base64 và lưu file
#             import base64
#             img_data = img_base64.split(",")[1]
#             with open(output_path, "wb") as f:
#                 f.write(base64.b64decode(img_data))
#
#         elif img_src.startswith("http"):
#             # HTTP URL: download trực tiếp
#             response = await page.request.get(img_src)
#             with open(output_path, "wb") as f:
#                 f.write(await response.body())
#
#         else:
#             # Fallback: screenshot element
#             await result_img.screenshot(path=str(output_path))
#
#     except Exception as e:
#         logger.warning(f"Download bằng URL thất bại: {e}. Dùng element screenshot.")
#         await result_img.screenshot(path=str(output_path))
#
#     # Verify file hợp lệ (> 10KB, đúng format PNG)
#     file_size = output_path.stat().st_size
#     if file_size < 10_000:  # < 10KB = ảnh lỗi/trống
#         output_path.unlink()
#         raise ValueError(f"File ảnh quá nhỏ ({file_size} bytes), có thể bị lỗi")
#
#     logger.info(f"Đã lưu ảnh: {output_path} ({file_size/1024:.1f}KB)")
#     return output_path

📌 TASK 2.4 — Error Handling & Retry Strategy
python# Prompt cho AI:
# Viết các custom exception classes và _update_koc_phase_status_sync() helper.
#
# 1. Custom Exceptions (file: app/koc_studio/workers/exceptions.py):
#
# class SessionExpiredError(Exception):
#     """Google session đã hết hạn, cần chạy auth_generator lại"""
#     pass
#
# class ElementNotFoundError(Exception):
#     """Không tìm thấy DOM element cần thiết"""
#     pass
#
# class ImageGenerationError(Exception):
#     """Lỗi trong quá trình tạo ảnh"""
#     pass
#
#
# 2. _update_koc_phase_status_sync() — Sync version cho Celery:
#
# def _update_koc_phase_status_sync(koc_id: str, saved_files: list[str]):
#     """
#     Dùng sync SQLAlchemy (không async) để Celery worker cập nhật DB.
#     Celery worker KHÔNG dùng được async DB session của FastAPI.
#     Cần tạo riêng sync engine.
#     """
#     from sqlalchemy import create_engine
#     from sqlalchemy.orm import sessionmaker
#
#     # Đổi asyncpg -> psycopg2 cho sync engine
#     sync_url = settings.DATABASE_URL.replace("+asyncpg", "")
#     engine = create_engine(sync_url)
#     Session = sessionmaker(engine)
#
#     with Session() as session:
#         koc = session.query(KOCProfile).filter_by(id=koc_id).first()
#         if koc:
#             phase_status = dict(koc.phase_status or {})
#             phase_status["phase_2"] = "started"  # Sẽ cập nhật thành passed sau khi user chọn
#
#             asset_paths = dict(koc.asset_paths or {})
#             asset_paths["generated_portraits"] = saved_files
#
#             koc.phase_status = phase_status
#             koc.asset_paths = asset_paths
#             flag_modified(koc, "phase_status")
#             flag_modified(koc, "asset_paths")
#             session.commit()
#
#
# 3. Retry decorator config trong Celery task:
#
# @celery_app.task(
#     bind=True,
#     max_retries=3,
#     default_retry_delay=60,  # Đợi 60s trước khi retry
#     autoretry_for=(ImageGenerationError, TimeoutError),  # Auto retry
#     dont_autoretry_for=(SessionExpiredError,),  # KHÔNG retry nếu session expired
#     rate_limit="2/m",  # Giới hạn 2 tasks/phút để tránh Google block
# )
#
# 4. Session health check helper:
# async def _check_session_valid(page: Page) -> bool:
#     """Kiểm tra session còn hiệu lực không"""
#     await page.goto("https://labs.google/fx/vi/tools/flow")
#     await page.wait_for_load_state("networkidle")
#     if "accounts.google.com" in page.url:
#         return False
#     # Kiểm tra có user avatar (chứng tỏ đã login) không
#     try:
#         await page.wait_for_selector("img[aria-label*='Google Account']", timeout=5000)
#         return True
#     except:
#         return False

📌 TASK 2.5 — Frontend: Polling + Gallery UI
File: frontend/src/features/koc_studio/hooks/useTaskStatus.ts
typescript// Prompt cho AI:
// Viết TanStack Query hook để poll Celery task status.
//
// export function useTaskStatus(kocId: string, taskId: string | null) {
//   return useQuery({
//     queryKey: ['task-status', taskId],
//     queryFn: async () => {
//       const res = await api.get<TaskStatusResponse>(
//         `/api/v1/visual/${kocId}/status/${taskId}`
//       )
//       return res.data
//     },
//     enabled: !!taskId,
//     refetchInterval: (data) => {
//       // Dừng polling khi task xong
//       if (!data) return 3000
//       if (data.status === 'SUCCESS' || data.status === 'FAILURE') return false
//       return 3000  // Poll mỗi 3 giây khi PENDING/STARTED
//     },
//     staleTime: 0,  // Không cache kết quả cũ
//   })
// }
//
// export function useKOCAssets(kocId: string, enabled: boolean) {
//   return useQuery({
//     queryKey: ['koc-assets', kocId],
//     queryFn: async () => {
//       const res = await api.get<AssetFile[]>(`/api/v1/visual/${kocId}/assets`)
//       return res.data
//     },
//     enabled,
//     staleTime: 10000,
//   })
// }
//
// export function useSelectMainVisual(kocId: string) {
//   const queryClient = useQueryClient()
//   return useMutation({
//     mutationFn: (filename: string) =>
//       api.post(`/api/v1/visual/${kocId}/select-main`, { selected_filename: filename }),
//     onSuccess: () => {
//       queryClient.invalidateQueries({ queryKey: ['koc', kocId] })
//       toast.success('Đã chọn ảnh đại diện!')
//     }
//   })
// }
File: frontend/src/features/koc_studio/components/VisualIdentityPanel.tsx
typescript// Prompt cho AI:
// Viết React component VisualIdentityPanel hoàn chỉnh.
//
// STATE:
// - taskId: string | null (lưu Celery task_id sau khi trigger generate)
// - selectedFile: string | null (file user đang xem)
// - confirmedMain: string | null (file user đã chọn làm ảnh chính)
//
// SECTIONS:
//
// 1. GENERATE BUTTON SECTION:
//    Button "Tạo ảnh KOC" với:
//    - Count selector: "Số ảnh muốn tạo" 1-8 (default 4)
//    - Optional: "Gợi ý thêm" text input
//    - onClick: gọi POST /visual/{kocId}/generate → lưu taskId vào state
//    - Loading state khi đang call API
//
// 2. PROGRESS SECTION (hiển thị khi taskId !== null và chưa SUCCESS):
//    - Animated progress bar (fake progress: 0-90% trong 60s, dừng tại 90%)
//    - Status text: "Đang khởi tạo..." / "AI đang vẽ chân dung..." / "Hoàn thành!"
//    - Thời gian ước tính: "~2 phút"
//    - Nút "Hủy" (chỉ UI, không cancel Celery task thực sự vì khó)
//
//    useTaskStatus() polling → khi SUCCESS: refetch assets, hide progress
//    useTaskStatus() → khi FAILURE: hiển thị error toast + "Thử lại" button
//
// 3. GALLERY SECTION (hiển thị khi có assets):
//    Grid 2x2 (hoặc tự dynamic theo count)
//    Mỗi ảnh:
//    - <img src="/api/v1/visual/{kocId}/assets/{filename}">
//    - Hover: hiển thị overlay với nút "Chọn làm ảnh chính"
//    - Border xanh khi đang là confirmed main
//    - Click ảnh: mở modal xem ảnh to
//
// 4. CONFIRMATION SECTION (hiển thị khi đã chọn main):
//    - Preview ảnh đã chọn
//    - Badge "Ảnh đại diện chính"
//    - Nút "Đổi ảnh khác" → quay về gallery
//    - Nút "Xác nhận & Tiếp tục Phase 3" → call useSelectMainVisual mutation
//
// 5. EMPTY STATE (chưa có ảnh nào):
//    - Icon placeholder
//    - Text hướng dẫn
//
// CSS: dùng Tailwind. Ảnh trong gallery dùng aspect-ratio: square.
// Loading skeleton cho gallery khi đang fetch.

📌 TASK 2.6 — Session Monitor Cron Job
python# Prompt cho AI:
# Viết Celery beat task chạy định kỳ mỗi 24h để kiểm tra session còn hợp lệ.
# Nếu session expired → gửi alert (log critial + có thể gửi email/webhook).
#
# File: backend/app/koc_studio/workers/session_monitor.py
#
# @celery_app.task(name="workers.session_monitor.check_google_session")
# def check_google_session():
#     """
#     Chạy mỗi 24h qua Celery Beat.
#     Mở browser, thử vào Labs FX, kiểm tra còn login không.
#     """
#     result = asyncio.run(_async_check_session())
#     if not result["valid"]:
#         logger.critical(
#             "CRITICAL: Google session đã hết hạn! "
#             "Chạy ngay: python scripts/auth_generator_google.py"
#         )
#         # TODO: Gửi webhook/email alert ở đây
#     return result
#
# # Thêm vào celery_app.conf:
# from celery.schedules import crontab
# celery_app.conf.beat_schedule = {
#     "check-google-session-daily": {
#         "task": "workers.session_monitor.check_google_session",
#         "schedule": crontab(hour=8, minute=0),  # Chạy lúc 8h sáng mỗi ngày
#     },
# }

📌 TASK 2.7 — Unit & Integration Tests Phase 2
python# Prompt cho AI:
# Viết test cases cho Phase 2.
#
# File: backend/tests/unit/test_visual_prompt_service.py
#
# Test 1: test_generate_visual_prompt_output_not_empty
#   - Mock Gemini API response trả về "A beautiful Vietnamese woman..."
#   - Assert output dài hơn 50 chars
#   - Assert không có ``` trong output
#
# Test 2: test_generate_visual_prompt_markdown_stripped
#   - Mock Gemini trả về "```\nA photo of...\n```"
#   - Assert output KHÔNG có ```
#
# Test 3: test_visual_prompt_uses_correct_market
#   - KOC với market="VN"
#   - Gọi generate_visual_prompt
#   - Assert Jinja2 template render có chứa "Vietnamese" trong meta_prompt
#
#
# File: backend/tests/unit/test_google_labs_worker.py
#
# Test 4: test_worker_raises_when_session_file_missing
#   - settings.GOOGLE_SESSION_FILE = "/tmp/nonexistent.json"
#   - Gọi _async_generate_koc_visuals
#   - Assert raises FileNotFoundError với message rõ ràng
#
# Test 5: test_session_expired_detection
#   - Mock page.url = "https://accounts.google.com/signin/..."
#   - Assert raises SessionExpiredError
#
# Test 6: test_blob_url_image_download
#   - Mock page.evaluate trả về "data:image/png;base64,iVBORw0KGgo..."
#   - Assert file được tạo
#   - Assert file size > 0
#
#
# File: backend/tests/integration/test_visual_api.py
#
# Test 7: test_generate_endpoint_returns_task_id_immediately
#   - Mock Celery task delay() không chạy thực
#   - POST /visual/{koc_id}/generate
#   - Assert response có task_id
#   - Assert response time < 2 giây (non-blocking)
#
# Test 8: test_task_status_pending
#   - Mock AsyncResult.state = "PENDING"
#   - GET /visual/{koc_id}/status/{task_id}
#   - Assert status == "PENDING"
#
# Test 9: test_select_main_visual_updates_phase_status
#   - Tạo KOC, copy file PNG test vào assets dir
#   - POST /visual/{koc_id}/select-main với filename hợp lệ
#   - GET /kocs/{koc_id}
#   - Assert phase_status["phase_2"] == "passed"
#   - Assert asset_paths["main_koc_reference"] == filename

🗓

️ TIMELINE PHASE 2
Task | File | Thời gian | Rủi ro
--- | --- | --- | ---
2.0 Auth Generatorscripts/auth_generator_google.py1hThấp2.1 Jinja2 Template + VisualPromptServiceprompts/visual_prompt.j2 + visual_prompt_service.py1.5hThấp2.2 API Endpointsvisual_router.py1.5hThấp2.3 Celery Task + Browser Initgoogle_labs_worker.py (phần đầu)2hTrung bình2.4 _generate_single_image()google_labs_worker.py (phần core)3hCao2.5 Error Handlingexceptions.py + retry logic1hThấp2.6 Frontend Polling + GalleryVisualIdentityPanel.tsx2.5hTrung bình2.7 Session Monitorsession_monitor.py45mThấp2.8 TestsTest files2hThấpTổng~15h

🔴 CHECKLIST QUAN TRỌNG KHI FEED AI CODE
Trước khi feed TASK 2.3 và 2.4 cho AI, thêm câu này vào đầu prompt:

"File google_labs_worker.py là Playwright automation script. Hãy viết defensive code với NHIỀU fallback selectors. Mọi wait_for_selector phải có try/except. Mọi download phải có 3 phương án: blob URL → http URL → element screenshot. Không viết code giả định selector cố định sẽ hoạt động mãi mãi."




---

# PHẦN BỔ SUNG — PLAN CÁC PHASE SAU PHASE 2

> Phần này viết tiếp các phase còn đang phân tích dang dở sau Phase 2.  
> Mục tiêu: hoàn thiện toàn bộ AI KOC Studio từ KOC Identity → Voice → Sales Brain → Script → Compliance → Demo Video → Affiliate Campaign Video → Scale thành all-in-one AFF tool.

---

# 🟣 PHASE 3 — KOC VOICE IDENTITY / OMNIVOICE TTS

## 🎯 Mục tiêu Phase 3

Sau Phase 1 đã có hồ sơ KOC và Phase 2 đã có chân dung / visual identity, Phase 3 tạo **giọng nói cố định cho KOC**.

KOC AI không chỉ có mặt, mà phải có giọng nói riêng, cách nói riêng, nhịp nói riêng. Đây là phần cực kỳ quan trọng vì người xem có cảm giác đây là một “người thật” đang review, không phải video AI generic.

## ✅ Output cuối Phase 3

Sau Phase 3, mỗi KOC phải có:

- `voice_profile.json` — cấu hình giọng nói chuẩn của KOC.
- `sample_voice.mp3` — audio sample 10–20 giây để nghe thử.
- `speaking_style.json` — phong cách nói chuyện.
- `voice_test_script.txt` — script ngắn dùng để test giọng.
- `phase_status["phase_3"] = "passed"` sau khi user xác nhận giọng.

## ⚠️ Nguyên tắc quan trọng

- Chỉ dùng OmniVoice API theo spec đã chốt.
- Không để mỗi scene một giọng khác nhau.
- KOC phải có `voice_id` cố định.
- Tất cả video sau này phải lấy voice từ `koc.asset_paths["voice_profile"]` hoặc `koc.voice_config`.
- Không generate TTS trực tiếp rời rạc ở từng module nếu chưa qua `VoiceService`.

---

## 📌 TASK 3.1 — Mở rộng Database Model cho Voice Identity

File cần sửa:

```txt
backend/app/koc_studio/models/koc_profile.py
```

Prompt cho AI code:

```python
# Hãy mở rộng SQLAlchemy model KOCProfile để hỗ trợ Voice Identity.
#
# Thêm các columns sau:
#
# voice_config: JSONB, default=dict
#   # Ví dụ:
#   # {
#   #   "provider": "omnivoice",
#   #   "voice_id": "hoai_my_female_warm",
#   #   "voice_name": "Hoài Mỹ",
#   #   "gender": "female",
#   #   "age_tone": "young_adult",
#   #   "speed": 1.0,
#   #   "pitch": 0,
#   #   "emotion": "friendly",
#   #   "stability": 0.75,
#   #   "sample_audio_path": "data/kocs/{id}/assets/sample_voice.mp3"
#   # }
#
# speaking_style: JSONB, default=dict
#   # Ví dụ:
#   # {
#   #   "tone": "friendly_expert",
#   #   "pace": "medium_fast",
#   #   "sentence_style": "short_clear",
#   #   "use_slang": false,
#   #   "cta_style": "soft_direct",
#   #   "trust_style": "honest_review"
#   # }
#
# Lưu ý:
# - Dùng MutableDict hoặc flag_modified khi update JSONB.
# - Không phá schema hiện tại.
# - Thêm comment rõ ràng cho từng field.
```

---

## 📌 TASK 3.2 — Pydantic Schemas cho Voice

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm các Pydantic v2 schemas cho Voice Identity.
#
# 1. Enum VoiceGenderEnum:
#    - male
#    - female
#    - neutral
#
# 2. Enum VoiceToneEnum:
#    - warm
#    - energetic
#    - calm
#    - expert
#    - friendly
#    - luxury
#    - youthful
#
# 3. Enum SpeakingPaceEnum:
#    - slow
#    - medium
#    - medium_fast
#    - fast
#
# 4. VoiceConfigRequest:
#    - voice_id: str
#    - voice_name: str
#    - gender: VoiceGenderEnum
#    - tone: VoiceToneEnum
#    - speed: float = Field(default=1.0, ge=0.75, le=1.25)
#    - pitch: int = Field(default=0, ge=-5, le=5)
#    - emotion: str = Field(default="friendly")
#    - stability: float = Field(default=0.75, ge=0.0, le=1.0)
#
# 5. SpeakingStyleRequest:
#    - tone: str
#    - pace: SpeakingPaceEnum
#    - sentence_style: str
#    - use_slang: bool = False
#    - cta_style: str
#    - trust_style: str
#
# 6. GenerateVoiceSampleRequest:
#    - voice_config: VoiceConfigRequest
#    - speaking_style: SpeakingStyleRequest | None = None
#    - sample_script: str | None = None
#
# 7. GenerateVoiceSampleResponse:
#    - task_id: str
#    - koc_id: UUID
#    - message: str
#    - estimated_time_seconds: int
#
# 8. VoiceAssetResponse:
#    - filename: str
#    - url: str
#    - size: int
#    - created_at: datetime
#
# 9. ConfirmVoiceRequest:
#    - selected_sample_filename: str
#    - voice_config: VoiceConfigRequest
#    - speaking_style: SpeakingStyleRequest
```

---

## 📌 TASK 3.3 — Speaking Style Prompt Template

File cần tạo:

```txt
backend/app/koc_studio/prompts/speaking_style.j2
```

Nội dung template:

```jinja
You are an expert TikTok Shop affiliate scriptwriter and virtual KOC personality designer.

Create a speaking style profile for a virtual KOC with the following identity:

KOC Profile:
- Name: {{ koc.name }}
- Market: {{ koc.market }}
- Gender: {{ koc.gender }}
- Age range: {{ koc.age_range }}
- Main niche: {{ koc.main_niche }}
- Audience: {{ koc.audience | join(", ") }}
- Personality: {{ koc.personality | join(", ") }}
- Content style: {{ koc.content_style }}
- Expertise level: {{ koc.expertise_level }}

Output a JSON object only with this exact structure:

{
  "tone": "friendly_expert | energetic_friend | calm_advisor | honest_reviewer | luxury_consultant",
  "pace": "slow | medium | medium_fast | fast",
  "sentence_style": "short_clear | conversational | emotional | educational | story_driven",
  "use_slang": true or false,
  "cta_style": "soft_direct | urgent_clear | friendly_invite | expert_recommendation",
  "trust_style": "honest_review | personal_experience | evidence_based | comparison_based",
  "do_say": ["list of phrase patterns this KOC should use"],
  "do_not_say": ["list of phrase patterns this KOC should avoid"],
  "sample_lines": ["3 short lines in the KOC voice"]
}

Rules:
- Output valid JSON only.
- No markdown.
- No explanation.
- Keep it suitable for affiliate product review.
- Avoid exaggerated medical, financial, or guaranteed-result claims.
```

---

## 📌 TASK 3.4 — Voice Service

File cần tạo:

```txt
backend/app/koc_studio/services/voice_service.py
```

Prompt cho AI code:

```python
# Viết VoiceService class hoàn chỉnh.
#
# Class này chịu trách nhiệm:
# 1. Sinh speaking style bằng Gemini.
# 2. Tạo script test giọng nói.
# 3. Gọi OmniVoice API để tạo sample_voice.mp3.
# 4. Lưu file vào data/kocs/{koc_id}/assets/voice/.
# 5. Update DB voice_config và speaking_style.
#
# Methods cần có:
#
# class VoiceService:
#
#   async def generate_speaking_style(self, koc: KOCProfile) -> dict:
#       """
#       Render speaking_style.j2, gọi Gemini JSON mode.
#       Validate output có keys bắt buộc:
#       tone, pace, sentence_style, use_slang, cta_style, trust_style.
#       """
#
#   async def build_voice_test_script(self, koc: KOCProfile, speaking_style: dict) -> str:
#       """
#       Sinh script 10-20 giây để test giọng.
#       Nội dung nên là review sản phẩm giả định, không claim quá mức.
#       Ví dụ:
#       "Mình là Linh, hôm nay mình sẽ review nhanh một sản phẩm mà nhiều bạn đang hỏi..."
#       """
#
#   async def synthesize_omnivoice(
#       self,
#       text: str,
#       voice_config: dict,
#       output_path: Path,
#   ) -> Path:
#       """
#       Gọi OmniVoice API.
#       Yêu cầu:
#       - Dùng httpx.AsyncClient timeout 120s.
#       - Retry 3 lần với tenacity.
#       - Nếu API trả lỗi thì raise VoiceSynthesisError.
#       - Lưu response audio bytes vào output_path.
#       - Verify file > 5KB.
#       """
#
#   async def generate_voice_sample(
#       self,
#       db: AsyncSession,
#       koc_id: UUID,
#       voice_config: dict,
#       speaking_style: dict | None,
#       sample_script: str | None,
#   ) -> dict:
#       """
#       End-to-end:
#       - Load KOC.
#       - Nếu speaking_style None thì tự generate.
#       - Nếu sample_script None thì tự build.
#       - Gọi synthesize_omnivoice.
#       - Lưu voice_test_script.txt.
#       - Lưu sample_voice.mp3.
#       - Update koc.voice_config, koc.speaking_style, koc.asset_paths.
#       """
#
#   async def confirm_voice(
#       self,
#       db: AsyncSession,
#       koc_id: UUID,
#       selected_sample_filename: str,
#       voice_config: dict,
#       speaking_style: dict,
#   ) -> KOCProfile:
#       """
#       User xác nhận sample voice.
#       Update:
#       - asset_paths["sample_voice"]
#       - voice_config["sample_audio_path"]
#       - phase_status["phase_3"] = "passed"
#       """
#
# Custom exceptions:
# - VoiceSynthesisError
# - VoiceConfigError
# - VoiceAssetNotFoundError
```

---

## 📌 TASK 3.5 — Celery Worker cho OmniVoice

File cần tạo:

```txt
backend/app/koc_studio/workers/voice_worker.py
```

Prompt cho AI code:

```python
# Viết Celery worker cho Voice Generation.
#
# @celery_app.task(
#   bind=True,
#   max_retries=3,
#   default_retry_delay=30,
#   name="workers.voice_worker.generate_voice_sample"
# )
# def generate_voice_sample_task(self, koc_id: str, voice_config: dict, speaking_style: dict | None, sample_script: str | None):
#     """Sync wrapper cho async VoiceService."""
#     try:
#         return asyncio.run(_async_generate_voice_sample(koc_id, voice_config, speaking_style, sample_script))
#     except VoiceSynthesisError as exc:
#         raise self.retry(exc=exc)
#
# async def _async_generate_voice_sample(...):
#     - Tạo async DB session.
#     - Gọi VoiceService.generate_voice_sample().
#     - Return dict:
#       {
#         "koc_id": koc_id,
#         "sample_audio": ".../sample_voice.mp3",
#         "voice_test_script": ".../voice_test_script.txt",
#         "speaking_style": {...},
#         "status": "success"
#       }
#
# Lưu ý:
# - Không gọi OmniVoice trực tiếp từ router.
# - Router chỉ dispatch task để không block UI.
```

---

## 📌 TASK 3.6 — Voice API Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/voice_router.py
```

Prompt cho AI code:

```python
# Viết FastAPI router cho Voice Identity.
# prefix="/voice", tags=["Voice Identity"]
#
# Endpoints:
#
# POST /voice/{koc_id}/generate-sample
#   Body: GenerateVoiceSampleRequest
#   Validate KOC tồn tại.
#   Dispatch Celery task generate_voice_sample_task.delay(...)
#   Return GenerateVoiceSampleResponse.
#
# GET /voice/{koc_id}/status/{task_id}
#   Return TaskStatusResponse từ Celery AsyncResult.
#
# GET /voice/{koc_id}/assets
#   List audio files trong data/kocs/{koc_id}/assets/voice/*.mp3
#   Return list[VoiceAssetResponse].
#
# GET /voice/{koc_id}/assets/{filename}
#   Serve mp3 bằng FileResponse.
#   Validate path traversal.
#
# POST /voice/{koc_id}/confirm
#   Body: ConfirmVoiceRequest
#   Gọi VoiceService.confirm_voice().
#   Update phase_3 = passed.
#   Return KOCProfileResponse.
#
# POST /voice/{koc_id}/preview-text
#   Body: { "text": string, "voice_config": object }
#   Dùng để test nhanh câu bất kỳ.
#   Dispatch Celery task hoặc gọi service tùy độ dài text.
#
# GET /voice/presets
#   Return danh sách preset voice phù hợp:
#   - female_young_warm
#   - female_energetic_sales
#   - male_trustworthy_expert
#   - neutral_clean_narrator
#
# Mỗi preset có:
#   id, name, gender, tone, suitable_niches, default_speed, default_pitch.
```

---

## 📌 TASK 3.7 — Frontend VoiceIdentityPanel

File cần tạo / sửa:

```txt
frontend/src/features/koc_studio/components/VoiceIdentityPanel.tsx
frontend/src/features/koc_studio/hooks/useVoiceIdentity.ts
frontend/src/types/koc.ts
```

Prompt cho AI code:

```typescript
// Viết VoiceIdentityPanel hoàn chỉnh.
//
// Sections:
//
// 1. Voice Preset Selector
//    - Card grid các voice preset.
//    - Hiển thị gender, tone, suitable niche.
//    - Click để chọn.
//
// 2. Voice Fine-tuning Controls
//    - Speed slider 0.75 - 1.25.
//    - Pitch slider -5 tới +5.
//    - Emotion select: friendly, excited, calm, expert, sincere.
//    - Stability slider 0 - 1.
//
// 3. Speaking Style Builder
//    - Tone select.
//    - Pace select.
//    - Sentence style select.
//    - CTA style select.
//    - Trust style select.
//    - Checkbox: use slang.
//    - Button: "AI tự đề xuất speaking style theo KOC profile".
//
// 4. Sample Script Box
//    - Textarea 300-600 chars.
//    - Button "Tạo sample script tự động".
//
// 5. Generate Sample Button
//    - Gọi POST /voice/{kocId}/generate-sample.
//    - Poll task status mỗi 3 giây.
//    - Hiển thị progress.
//
// 6. Audio Preview
//    - HTML audio player.
//    - Danh sách các sample đã tạo.
//    - Button "Chọn giọng này làm giọng chính".
//
// 7. Confirmation State
//    - Badge: "Voice Identity Passed" nếu phase_3 passed.
//    - Button "Tiếp tục Phase 4 — Sales Brain".
//
// UX:
// - Không cho confirm nếu chưa có sample_voice.mp3.
// - Nếu phase_2 chưa passed thì hiển thị warning: cần tạo visual trước.
```

---

## 📌 TASK 3.8 — Tests Phase 3

Prompt cho AI code:

```python
# Tạo tests cho Voice Identity.
#
# File: backend/tests/unit/test_voice_service.py
#
# Test 1: test_generate_speaking_style_valid_json
#   - Mock Gemini trả JSON đúng schema.
#   - Assert có tone, pace, cta_style.
#
# Test 2: test_generate_speaking_style_invalid_json
#   - Mock Gemini trả text không phải JSON.
#   - Assert raise VoiceConfigError.
#
# Test 3: test_synthesize_omnivoice_success
#   - Mock httpx response audio bytes.
#   - Assert file mp3 được tạo > 5KB.
#
# Test 4: test_synthesize_omnivoice_api_error
#   - Mock status 500.
#   - Assert raise VoiceSynthesisError.
#
# File: backend/tests/integration/test_voice_api.py
#
# Test 5: test_generate_voice_sample_returns_task_id
#   - Mock Celery delay.
#   - POST /voice/{koc_id}/generate-sample.
#   - Assert response có task_id.
#
# Test 6: test_confirm_voice_updates_phase_3
#   - Tạo file sample_voice.mp3 giả trong assets/voice.
#   - POST /voice/{koc_id}/confirm.
#   - Assert phase_status["phase_3"] == "passed".
#
# Test 7: test_serve_voice_asset_path_traversal_blocked
#   - GET /voice/{koc_id}/assets/../../.env
#   - Assert 400 hoặc 404.
```

---

## 🗓️ TIMELINE PHASE 3

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 3.1 Extend DB model | `koc_profile.py` | 45m | Thấp |
| 3.2 Voice schemas | `schemas.py` | 45m | Thấp |
| 3.3 Speaking style template | `speaking_style.j2` | 30m | Thấp |
| 3.4 VoiceService | `voice_service.py` | 2h | Trung bình |
| 3.5 Voice worker | `voice_worker.py` | 1h | Trung bình |
| 3.6 Voice router | `voice_router.py` | 1h | Thấp |
| 3.7 Frontend panel | `VoiceIdentityPanel.tsx` | 2.5h | Trung bình |
| 3.8 Tests | test files | 1.5h | Thấp |
| Tổng |  | ~10h |  |

---

# 🟠 PHASE 4 — KOC SALES BRAIN / AFFILIATE PERSUASION ENGINE

## 🎯 Mục tiêu Phase 4

Phase 4 tạo “não bán hàng” cho KOC. Đây là phần quyết định KOC có giúp người làm AFF ra đơn hay không.

Một KOC AI không chỉ đọc script. Nó phải biết:

- Người mua đang đau ở đâu.
- Nỗi sợ / do dự khi mua là gì.
- Hook nào kéo người xem dừng lại.
- Trust angle nào phù hợp.
- CTA nào không quá lố nhưng vẫn thúc đẩy click.
- Niche nào cần tránh claim nguy hiểm.

## ✅ Output cuối Phase 4

Mỗi KOC có:

- `sales_brain.json`
- `hook_patterns.json`
- `trust_rules.json`
- `cta_patterns.json`
- `objection_bank.json`
- `phase_status["phase_4"] = "passed"`

---

## 📌 TASK 4.1 — Sales Brain Data Contract

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm schemas cho Sales Brain.
#
# class BuyerPain(BaseModel):
#   pain: str
#   intensity: Literal["low", "medium", "high"]
#   emotional_trigger: str
#   content_angle: str
#
# class BuyerObjection(BaseModel):
#   objection: str
#   response_strategy: str
#   safe_phrase: str
#
# class HookPattern(BaseModel):
#   hook_type: Literal[
#       "pain_first",
#       "curiosity_gap",
#       "mistake_warning",
#       "before_after_soft",
#       "myth_busting",
#       "social_context",
#       "problem_solution"
#   ]
#   template: str
#   example: str
#   risk_level: Literal["low", "medium", "high"]
#
# class TrustRule(BaseModel):
#   trust_type: Literal[
#       "honest_limitation",
#       "personal_experience",
#       "use_case_fit",
#       "comparison",
#       "evidence_reference",
#       "expectation_setting"
#   ]
#   rule: str
#   example_phrase: str
#
# class CTAPattern(BaseModel):
#   cta_type: Literal["soft", "direct", "urgent", "educational", "deal_based"]
#   template: str
#   when_to_use: str
#   avoid_when: str
#
# class SalesBrain(BaseModel):
#   niche: str
#   target_audience: list[str]
#   buyer_pains: list[BuyerPain]
#   objections: list[BuyerObjection]
#   hook_patterns: list[HookPattern]
#   trust_rules: list[TrustRule]
#   cta_patterns: list[CTAPattern]
#   banned_claims: list[str]
#   safe_claim_guidelines: list[str]
#
# class GenerateSalesBrainRequest(BaseModel):
#   product_category_hint: str | None = None
#   target_platform: Literal["tiktok", "shopee", "youtube_shorts", "reels"] = "tiktok"
#   strict_compliance: bool = True
#
# class GenerateSalesBrainResponse(BaseModel):
#   koc_id: UUID
#   sales_brain: SalesBrain
#   status: str
```

---

## 📌 TASK 4.2 — Sales Brain Prompt Template

File cần tạo:

```txt
backend/app/koc_studio/prompts/sales_brain.j2
```

Nội dung:

```jinja
You are a senior affiliate marketing strategist specializing in TikTok Shop and short-form product review videos.

Build a Sales Brain for this virtual KOC.

KOC Identity:
- Name: {{ koc.name }}
- Market: {{ koc.market }}
- Gender: {{ koc.gender }}
- Age range: {{ koc.age_range }}
- Niche: {{ koc.main_niche }}
- Audience: {{ koc.audience | join(", ") }}
- Personality: {{ koc.personality | join(", ") }}
- Expertise level: {{ koc.expertise_level }}
- Content style: {{ koc.content_style }}

Voice / Speaking Style:
{{ speaking_style_json }}

Optional Product Category Hint:
{{ product_category_hint or "No specific product category. Build a reusable niche-level sales brain." }}

Target Platform:
{{ target_platform }}

Generate a JSON object only. No markdown. No explanation.

Required JSON structure:
{
  "niche": "...",
  "target_audience": ["..."],
  "buyer_pains": [
    {
      "pain": "...",
      "intensity": "low | medium | high",
      "emotional_trigger": "...",
      "content_angle": "..."
    }
  ],
  "objections": [
    {
      "objection": "...",
      "response_strategy": "...",
      "safe_phrase": "..."
    }
  ],
  "hook_patterns": [
    {
      "hook_type": "pain_first | curiosity_gap | mistake_warning | before_after_soft | myth_busting | social_context | problem_solution",
      "template": "...",
      "example": "...",
      "risk_level": "low | medium | high"
    }
  ],
  "trust_rules": [
    {
      "trust_type": "honest_limitation | personal_experience | use_case_fit | comparison | evidence_reference | expectation_setting",
      "rule": "...",
      "example_phrase": "..."
    }
  ],
  "cta_patterns": [
    {
      "cta_type": "soft | direct | urgent | educational | deal_based",
      "template": "...",
      "when_to_use": "...",
      "avoid_when": "..."
    }
  ],
  "banned_claims": ["..."],
  "safe_claim_guidelines": ["..."]
}

Rules:
- Must be practical for affiliate sellers who do not own the product physically.
- Must not invent fake proof, fake reviews, fake personal usage unless the user provides evidence.
- Must avoid guaranteed results.
- For health, beauty, finance, parenting, fitness: add stricter banned claims.
- Hooks must feel native to short-form video, not corporate ad copy.
```

---

## 📌 TASK 4.3 — SalesBrainService

File cần tạo:

```txt
backend/app/koc_studio/services/sales_brain_service.py
```

Prompt cho AI code:

```python
# Viết SalesBrainService hoàn chỉnh.
#
# Methods:
#
# class SalesBrainService:
#
#   async def generate_sales_brain(
#       self,
#       db: AsyncSession,
#       koc_id: UUID,
#       product_category_hint: str | None,
#       target_platform: str,
#       strict_compliance: bool = True,
#   ) -> SalesBrain:
#       """
#       - Load KOC.
#       - Require phase_1 passed.
#       - Nên require phase_3 passed nếu muốn dùng speaking_style tốt hơn,
#         nhưng không bắt buộc tuyệt đối.
#       - Render sales_brain.j2.
#       - Gọi Gemini JSON mode.
#       - Parse bằng Pydantic SalesBrain.
#       - Validate số lượng tối thiểu:
#         buyer_pains >= 5
#         objections >= 5
#         hook_patterns >= 8
#         trust_rules >= 5
#         cta_patterns >= 5
#       - Save vào koc.asset_paths hoặc koc.sales_brain JSONB.
#       - Update phase_status["phase_4"] = "passed".
#       """
#
#   def validate_sales_brain(self, sales_brain: SalesBrain) -> list[str]:
#       """
#       Trả list issues nếu thiếu field hoặc quá ít data.
#       Không cho pass nếu:
#       - hook dùng claim quá đà.
#       - banned_claims rỗng với niche high-risk.
#       - cta toàn urgent/deal mà không có soft/direct.
#       """
#
#   async def save_sales_brain_file(self, koc_id: UUID, sales_brain: dict) -> Path:
#       """
#       Lưu file data/kocs/{koc_id}/sales/sales_brain.json.
#       """
```

---

## 📌 TASK 4.4 — Sales Brain API Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/sales_brain_router.py
```

Prompt cho AI code:

```python
# Viết router prefix="/sales-brain", tags=["Sales Brain"]
#
# Endpoints:
#
# POST /sales-brain/{koc_id}/generate
#   Body: GenerateSalesBrainRequest
#   Gọi SalesBrainService.generate_sales_brain()
#   Return GenerateSalesBrainResponse
#
# GET /sales-brain/{koc_id}
#   Return sales_brain hiện tại nếu có.
#   Nếu chưa có return 404.
#
# PATCH /sales-brain/{koc_id}
#   Cho user edit thủ công một phần sales brain.
#   Body: Partial SalesBrain JSON.
#   Validate lại bằng Pydantic.
#
# POST /sales-brain/{koc_id}/validate
#   Chạy validate_sales_brain.
#   Return:
#   {
#     "valid": bool,
#     "issues": list[str],
#     "risk_level": "low|medium|high"
#   }
```

---

## 📌 TASK 4.5 — Frontend SalesBrainPanel

File cần tạo:

```txt
frontend/src/features/koc_studio/components/SalesBrainPanel.tsx
frontend/src/features/koc_studio/hooks/useSalesBrain.ts
```

Prompt cho AI code:

```typescript
// Viết SalesBrainPanel hoàn chỉnh.
//
// Sections:
//
// 1. Generate Sales Brain
//    - Product category hint input.
//    - Platform select: TikTok, Shopee, Reels, YouTube Shorts.
//    - Strict compliance toggle.
//    - Button "Tạo Sales Brain".
//
// 2. Buyer Pain Map
//    - Hiển thị buyer_pains dạng cards.
//    - Mỗi card có pain, intensity badge, emotional trigger, content angle.
//    - Cho edit inline.
//
// 3. Hook Pattern Library
//    - Table/list hook_patterns.
//    - Filter theo hook_type.
//    - Risk badge.
//    - Copy template button.
//
// 4. Objection Bank
//    - List objections + response_strategy + safe_phrase.
//
// 5. Trust Rules
//    - Cards cho mỗi trust rule.
//    - Highlight: không được fake proof.
//
// 6. CTA Patterns
//    - Tabs soft/direct/urgent/educational/deal_based.
//
// 7. Compliance Preview
//    - Banned claims.
//    - Safe claim guidelines.
//    - Button "Validate Sales Brain".
//
// 8. Save / Confirm
//    - Button "Lưu Sales Brain & tiếp tục Phase 5".
//
// UX:
// - Nếu chưa có voice identity, vẫn cho tạo nhưng warning rằng speaking style chưa tối ưu.
// - Nếu niche health/finance/beauty thì bật strict compliance mặc định.
```

---

## 📌 TASK 4.6 — Tests Phase 4

Prompt cho AI code:

```python
# Tests Phase 4.
#
# File: backend/tests/unit/test_sales_brain_service.py
#
# Test 1: test_sales_brain_valid_minimum_counts
#   - Mock Gemini trả đủ buyer_pains, hooks, objections, trust, cta.
#   - Assert pass.
#
# Test 2: test_sales_brain_rejects_empty_banned_claims_for_health
#   - KOC niche health.
#   - banned_claims = []
#   - Assert validate trả issue.
#
# Test 3: test_sales_brain_rejects_fake_proof_hook
#   - Hook có "thousands of people bought" nhưng không evidence.
#   - Assert issue.
#
# File: backend/tests/integration/test_sales_brain_api.py
#
# Test 4: test_generate_sales_brain_success
#   - POST /sales-brain/{koc_id}/generate.
#   - Assert phase_4 passed.
#
# Test 5: test_validate_sales_brain_endpoint
#   - POST validate.
#   - Assert valid bool và issues list.
```

---

## 🗓️ TIMELINE PHASE 4

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 4.1 Schemas | `schemas.py` | 1h | Thấp |
| 4.2 Prompt template | `sales_brain.j2` | 1h | Trung bình |
| 4.3 Service | `sales_brain_service.py` | 2h | Trung bình |
| 4.4 Router | `sales_brain_router.py` | 1h | Thấp |
| 4.5 Frontend panel | `SalesBrainPanel.tsx` | 3h | Trung bình |
| 4.6 Tests | test files | 1.5h | Thấp |
| Tổng |  | ~9.5h |  |

---

# 🔵 PHASE 5 — KOC SCRIPT ENGINE / REVIEW SCRIPT GENERATION

## 🎯 Mục tiêu Phase 5

Phase 5 biến KOC từ một profile tĩnh thành một nhân vật có thể **viết kịch bản review sản phẩm theo đúng giọng, đúng sales brain, đúng compliance**.

Đây là bước tạo script cho KOC trước khi tạo video thật.

## ✅ Output cuối Phase 5

- `script_templates.json`
- `test_review_script.json`
- `script_score_report.json`
- `phase_status["phase_5"] = "passed"`

---

## 📌 TASK 5.1 — Product Input Schema

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm schemas cho Product Input và Script Generation.
#
# class ProductEvidence(BaseModel):
#   source_type: Literal["user_input", "product_page", "review", "image", "manual_note"]
#   text: str
#   confidence: float = Field(ge=0, le=1)
#
# class ProductInfo(BaseModel):
#   product_name: str
#   product_category: str
#   product_url: str | None = None
#   price_text: str | None = None
#   key_features: list[str] = []
#   target_customer: list[str] = []
#   pain_points: list[str] = []
#   objections: list[str] = []
#   evidence: list[ProductEvidence] = []
#   user_notes: str | None = None
#
# class GenerateScriptRequest(BaseModel):
#   product: ProductInfo
#   duration_seconds: int = Field(default=45, ge=15, le=90)
#   platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
#   script_goal: Literal["click", "add_to_cart", "trust", "educate", "conversion"] = "click"
#   hook_style: str | None = None
#   cta_style: str | None = None
#   strict_compliance: bool = True
#
# class ScriptSegment(BaseModel):
#   index: int
#   role: Literal["hook", "problem", "solution", "proof", "demo", "objection", "cta"]
#   text: str
#   estimated_seconds: float
#   visual_hint: str
#   emotion: str
#
# class ReviewScript(BaseModel):
#   title: str
#   total_estimated_seconds: float
#   segments: list[ScriptSegment]
#   full_script: str
#   hook: str
#   cta: str
#   compliance_notes: list[str]
#   missing_evidence_warnings: list[str]
#
# class ScriptScoreReport(BaseModel):
#   hook_score: int = Field(ge=0, le=100)
#   clarity_score: int = Field(ge=0, le=100)
#   trust_score: int = Field(ge=0, le=100)
#   cta_score: int = Field(ge=0, le=100)
#   compliance_score: int = Field(ge=0, le=100)
#   overall_score: int = Field(ge=0, le=100)
#   issues: list[str]
#   suggestions: list[str]
```

---

## 📌 TASK 5.2 — Script Generation Prompt Template

File cần tạo:

```txt
backend/app/koc_studio/prompts/review_script.j2
```

Nội dung:

```jinja
You are a high-converting short-form affiliate video scriptwriter.

Write a product review script for a virtual KOC.

KOC Identity:
{{ koc_json }}

Voice / Speaking Style:
{{ speaking_style_json }}

Sales Brain:
{{ sales_brain_json }}

Product Info:
{{ product_json }}

Video Requirements:
- Duration: {{ duration_seconds }} seconds
- Platform: {{ platform }}
- Goal: {{ script_goal }}
- Hook style preference: {{ hook_style or "auto select best hook" }}
- CTA style preference: {{ cta_style or "auto select best CTA" }}

Return valid JSON only with this structure:

{
  "title": "...",
  "total_estimated_seconds": 45,
  "segments": [
    {
      "index": 1,
      "role": "hook | problem | solution | proof | demo | objection | cta",
      "text": "spoken line here",
      "estimated_seconds": 4.5,
      "visual_hint": "what should appear on screen",
      "emotion": "curious | excited | sincere | confident | urgent | calm"
    }
  ],
  "full_script": "...",
  "hook": "...",
  "cta": "...",
  "compliance_notes": ["..."],
  "missing_evidence_warnings": ["..."]
}

Rules:
- Do not invent fake reviews, fake sales numbers, fake before-after, fake personal use.
- If product evidence is missing, use safe phrasing like "nếu bạn đang tìm...", "điểm mình thấy đáng chú ý là...".
- Keep spoken lines natural and short.
- Segment timing must sum close to target duration.
- Avoid medical/financial guaranteed claims.
- CTA should encourage checking product link, not force purchase.
```

---

## 📌 TASK 5.3 — ScriptService

File cần tạo:

```txt
backend/app/koc_studio/services/script_service.py
```

Prompt cho AI code:

```python
# Viết ScriptService hoàn chỉnh.
#
# Methods:
#
# async def generate_review_script(db, koc_id, request: GenerateScriptRequest) -> ReviewScript:
#   - Load KOC.
#   - Require phase_4 passed.
#   - Load sales_brain.json.
#   - Render review_script.j2.
#   - Gọi Gemini JSON mode.
#   - Parse ReviewScript.
#   - Validate timing:
#       abs(total_estimated_seconds - duration_seconds) <= 8
#       mỗi segment text không quá dài so với estimated_seconds.
#   - Save file:
#       data/kocs/{koc_id}/scripts/{timestamp}_review_script.json
#   - Return ReviewScript.
#
# async def score_script(db, koc_id, script: ReviewScript, product: ProductInfo) -> ScriptScoreReport:
#   - Chấm điểm script dựa trên rule-based + Gemini judge.
#   - Các tiêu chí:
#       hook_score
#       clarity_score
#       trust_score
#       cta_score
#       compliance_score
#   - Nếu compliance_score < 80 thì không cho phase_5 pass.
#
# async def regenerate_segment(db, koc_id, script_id, segment_index, instruction: str) -> ReviewScript:
#   - Chỉ regen một segment.
#   - Giữ tổng timing gần như cũ.
#   - Không làm mất role.
#
# async def confirm_script(db, koc_id, script_filename: str) -> KOCProfile:
#   - Set asset_paths["test_review_script"] = script_filename.
#   - Set phase_status["phase_5"] = "passed" nếu script_score >= threshold.
```

---

## 📌 TASK 5.4 — Script API Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/script_router.py
```

Prompt cho AI code:

```python
# Router prefix="/scripts", tags=["Script Engine"]
#
# Endpoints:
#
# POST /scripts/{koc_id}/generate-review
#   Body: GenerateScriptRequest
#   Return ReviewScript
#
# POST /scripts/{koc_id}/score
#   Body: { script: ReviewScript, product: ProductInfo }
#   Return ScriptScoreReport
#
# GET /scripts/{koc_id}
#   List script files.
#
# GET /scripts/{koc_id}/{filename}
#   Return script JSON.
#
# PATCH /scripts/{koc_id}/{filename}/segment/{segment_index}
#   Body: { instruction: string }
#   Regen 1 segment.
#
# POST /scripts/{koc_id}/confirm
#   Body: { script_filename: string }
#   Confirm script and update phase_5 passed if score ok.
```

---

## 📌 TASK 5.5 — Frontend ScriptEditorPanel

File cần tạo:

```txt
frontend/src/features/koc_studio/components/ScriptEditorPanel.tsx
frontend/src/features/koc_studio/hooks/useScriptEngine.ts
```

Prompt cho AI code:

```typescript
// Viết ScriptEditorPanel hoàn chỉnh.
//
// Sections:
//
// 1. Product Input Form
//    - Product name
//    - Product category
//    - Product URL optional
//    - Price text optional
//    - Key features tags
//    - Target customer tags
//    - Pain points tags
//    - Objections tags
//    - User notes textarea
//
// 2. Script Settings
//    - Duration slider 15-90s
//    - Platform select
//    - Goal select
//    - Hook style select optional
//    - CTA style select optional
//    - Strict compliance toggle
//
// 3. Generate Button
//    - Gọi POST /scripts/{kocId}/generate-review.
//
// 4. Script Timeline View
//    - Hiển thị từng segment theo role.
//    - Mỗi segment có:
//      role badge, text, estimated_seconds, visual_hint, emotion.
//    - Cho edit inline text.
//    - Button "Regen đoạn này" với input instruction.
//
// 5. Score Panel
//    - Hiển thị hook/clarity/trust/cta/compliance/overall.
//    - Issues và suggestions.
//
// 6. Confirm Script
//    - Chỉ enable nếu overall_score >= 80 và compliance_score >= 85.
//    - Button "Xác nhận script & tiếp tục Phase 6".
```

---

## 📌 TASK 5.6 — Tests Phase 5

Prompt cho AI code:

```python
# Tests Phase 5.
#
# Test 1: test_generate_script_valid_json
#   - Mock Gemini trả ReviewScript hợp lệ.
#   - Assert parse ok.
#
# Test 2: test_script_timing_close_to_target
#   - Tổng timing lệch > 8s.
#   - Assert validation issue.
#
# Test 3: test_script_rejects_fake_review_claim
#   - Script có "10,000 người đã mua" nhưng evidence rỗng.
#   - Assert compliance issue.
#
# Test 4: test_regenerate_segment_preserves_role
#   - Regen segment hook thì role vẫn hook.
#
# Test 5: test_confirm_script_requires_score_threshold
#   - score thấp thì không phase_5 passed.
```

---

## 🗓️ TIMELINE PHASE 5

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 5.1 Schemas | `schemas.py` | 1h | Thấp |
| 5.2 Prompt | `review_script.j2` | 1h | Trung bình |
| 5.3 Service | `script_service.py` | 3h | Cao |
| 5.4 Router | `script_router.py` | 1h | Thấp |
| 5.5 Frontend editor | `ScriptEditorPanel.tsx` | 3.5h | Trung bình |
| 5.6 Tests | test files | 2h | Trung bình |
| Tổng |  | ~11.5h |  |

---

# 🛡️ PHASE 6 — COMPLIANCE GUARD / CLAIM SAFETY / PLATFORM POLICY CHECK

## 🎯 Mục tiêu Phase 6

Phase 6 bảo vệ người dùng AFF khỏi script/video có claim nguy hiểm, vi phạm policy, fake proof, hoặc khiến video bị report / mất trust.

Đây là phase bắt buộc trước khi render demo video hoặc campaign video.

## ✅ Output cuối Phase 6

- `compliance_report.json`
- `safe_script.json`
- `claim_risk_map.json`
- `phase_status["phase_6"] = "passed"`

---

## 📌 TASK 6.1 — Compliance Schemas

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm schemas cho Compliance Guard.
#
# class ClaimRisk(BaseModel):
#   claim_text: str
#   risk_level: Literal["low", "medium", "high", "blocked"]
#   reason: str
#   suggested_rewrite: str | None = None
#
# class ComplianceReport(BaseModel):
#   passed: bool
#   overall_risk: Literal["low", "medium", "high", "blocked"]
#   claim_risks: list[ClaimRisk]
#   platform_warnings: list[str]
#   fake_proof_warnings: list[str]
#   missing_evidence_warnings: list[str]
#   required_rewrites: list[str]
#   safe_script: ReviewScript | None = None
#
# class RunComplianceRequest(BaseModel):
#   script: ReviewScript
#   product: ProductInfo
#   platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
#   strict_mode: bool = True
#
# class RewriteUnsafeScriptRequest(BaseModel):
#   script: ReviewScript
#   compliance_report: ComplianceReport
#   preserve_timing: bool = True
```

---

## 📌 TASK 6.2 — Compliance Prompt Template

File cần tạo:

```txt
backend/app/koc_studio/prompts/compliance_check.j2
```

Nội dung:

```jinja
You are a strict affiliate marketing compliance reviewer.

Review this short-form product script for unsafe claims, fake proof, exaggerated results, policy risks, and missing evidence.

KOC Niche:
{{ koc.main_niche }}

Product:
{{ product_json }}

Script:
{{ script_json }}

Platform:
{{ platform }}

Strict mode:
{{ strict_mode }}

Return valid JSON only with this structure:

{
  "passed": true or false,
  "overall_risk": "low | medium | high | blocked",
  "claim_risks": [
    {
      "claim_text": "...",
      "risk_level": "low | medium | high | blocked",
      "reason": "...",
      "suggested_rewrite": "..."
    }
  ],
  "platform_warnings": ["..."],
  "fake_proof_warnings": ["..."],
  "missing_evidence_warnings": ["..."],
  "required_rewrites": ["..."]
}

Rules:
- Block medical cure claims.
- Block guaranteed financial results.
- Block fake review/proof/sales volume if evidence is missing.
- Flag before-after transformation claims if no evidence.
- Flag personal-use statements if user does not provide evidence.
- Prefer safe rewrites that preserve persuasion but reduce risk.
```

---

## 📌 TASK 6.3 — ComplianceService

File cần tạo:

```txt
backend/app/koc_studio/services/compliance_service.py
```

Prompt cho AI code:

```python
# Viết ComplianceService hoàn chỉnh.
#
# Methods:
#
# async def run_compliance_check(db, koc_id, request: RunComplianceRequest) -> ComplianceReport:
#   - Load KOC.
#   - Rule-based precheck:
#       detect_fake_proof_phrases
#       detect_guarantee_phrases
#       detect_medical_claims
#       detect_financial_claims
#       detect_unverified_personal_use
#   - Render compliance_check.j2.
#   - Gọi Gemini JSON mode.
#   - Merge rule-based issues + Gemini issues.
#   - Determine passed:
#       no blocked claims
#       no high risk in strict mode
#       compliance_score ok
#   - Save compliance_report.json.
#
# async def rewrite_unsafe_script(db, koc_id, request: RewriteUnsafeScriptRequest) -> ReviewScript:
#   - Chỉ rewrite các segment có claim risk.
#   - Preserve timing nếu preserve_timing=True.
#   - Không thay đổi CTA nếu CTA safe.
#   - Return safe_script.
#
# def detect_fake_proof_phrases(text: str) -> list[str]:
#   - detect: "hàng nghìn người mua", "best seller", "review 5 sao", "cháy hàng" nếu không có evidence.
#
# def detect_guarantee_phrases(text: str) -> list[str]:
#   - detect: "chắc chắn", "cam kết", "100%", "đảm bảo khỏi", "kiếm tiền chắc".
#
# def detect_medical_claims(text: str) -> list[str]:
#   - detect: "chữa khỏi", "điều trị", "hết bệnh", "giảm cân chắc chắn".
#
# def detect_financial_claims(text: str) -> list[str]:
#   - detect: "lãi chắc", "x2 tài khoản", "thu nhập đảm bảo".
```

---

## 📌 TASK 6.4 — Compliance Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/compliance_router.py
```

Prompt cho AI code:

```python
# Router prefix="/compliance", tags=["Compliance Guard"]
#
# Endpoints:
#
# POST /compliance/{koc_id}/check
#   Body: RunComplianceRequest
#   Return ComplianceReport
#
# POST /compliance/{koc_id}/rewrite
#   Body: RewriteUnsafeScriptRequest
#   Return ReviewScript safe_script
#
# GET /compliance/{koc_id}/latest-report
#   Return compliance_report.json mới nhất.
#
# POST /compliance/{koc_id}/confirm
#   Body: { report_filename: string, safe_script_filename: string | None }
#   Nếu report.passed = true:
#     phase_status["phase_6"] = "passed"
#   Else reject.
```

---

## 📌 TASK 6.5 — Frontend ComplianceEditor

File cần tạo / sửa:

```txt
frontend/src/features/koc_studio/components/ComplianceEditor.tsx
frontend/src/features/koc_studio/hooks/useCompliance.ts
```

Prompt cho AI code:

```typescript
// Viết ComplianceEditor hoàn chỉnh.
//
// Sections:
//
// 1. Run Compliance Check
//    - Button "Kiểm tra claim & policy".
//    - Strict mode toggle.
//
// 2. Risk Summary
//    - Overall risk badge: low/medium/high/blocked.
//    - Passed/Failed state.
//
// 3. Claim Risk Map
//    - Table claim_text, risk_level, reason, suggested_rewrite.
//    - Highlight blocked/high risk bằng màu đỏ.
//
// 4. Missing Evidence Warnings
//    - List fake proof / missing evidence.
//
// 5. Rewrite Unsafe Script
//    - Button "Rewrite các câu nguy hiểm".
//    - Preview before/after từng segment.
//
// 6. Confirm
//    - Chỉ enable nếu passed.
//    - Button "Xác nhận compliance & tiếp tục Phase 7".
//
// UX:
// - Nếu blocked thì không cho confirm.
// - Nếu medium risk thì cho confirm nhưng warning.
```

---

## 📌 TASK 6.6 — Tests Phase 6

Prompt cho AI code:

```python
# Tests Phase 6.
#
# Test 1: test_detect_fake_proof_without_evidence
#   - text chứa "hàng nghìn người đã mua".
#   - evidence rỗng.
#   - Assert fake_proof warning.
#
# Test 2: test_detect_medical_cure_claim_blocked
#   - text chứa "chữa khỏi".
#   - Assert blocked.
#
# Test 3: test_rewrite_preserves_timing
#   - Rewrite unsafe segment.
#   - Assert estimated_seconds không đổi quá nhiều.
#
# Test 4: test_confirm_compliance_rejects_blocked_report
#   - report.passed false.
#   - POST confirm.
#   - Assert không phase_6 passed.
```

---

## 🗓️ TIMELINE PHASE 6

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 6.1 Schemas | `schemas.py` | 1h | Thấp |
| 6.2 Prompt | `compliance_check.j2` | 1h | Trung bình |
| 6.3 Service | `compliance_service.py` | 3h | Cao |
| 6.4 Router | `compliance_router.py` | 1h | Thấp |
| 6.5 Frontend | `ComplianceEditor.tsx` | 2.5h | Trung bình |
| 6.6 Tests | test files | 2h | Trung bình |
| Tổng |  | ~10.5h |  |

---

# 🟢 PHASE 7 — KOC TEST VIDEO / TALKING REVIEW DEMO

## 🎯 Mục tiêu Phase 7

Phase 7 tạo video test đầu tiên của KOC: ảnh KOC + giọng nói + script + caption + layout đơn giản.

Đây chưa phải campaign video affiliate hoàn chỉnh. Mục tiêu là kiểm tra:

- KOC nhìn có ổn không.
- Giọng có đồng bộ với nhân vật không.
- Script có tự nhiên không.
- Caption có rõ không.
- Video demo có đủ tốt để dùng làm KOC reference không.

## ✅ Output cuối Phase 7

- `koc_test_video.mp4`
- `caption.srt`
- `test_video_manifest.json`
- `phase_status["phase_7"] = "passed"`

---

## 📌 TASK 7.1 — Video Manifest Schema

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm schemas cho Test Video.
#
# class CaptionSegment(BaseModel):
#   start: float
#   end: float
#   text: str
#
# class TestVideoManifest(BaseModel):
#   koc_id: UUID
#   portrait_path: str
#   voice_audio_path: str
#   script_path: str
#   caption_path: str
#   output_video_path: str
#   duration_seconds: float
#   resolution: str = "1080x1920"
#   aspect_ratio: str = "9:16"
#   created_at: datetime
#
# class GenerateTestVideoRequest(BaseModel):
#   script_text: str | None = None
#   use_confirmed_script: bool = True
#   background_style: Literal["studio", "lifestyle", "gradient", "clean_product"] = "studio"
#   caption_style: Literal["tiktok", "minimal", "bold", "clean"] = "tiktok"
#   duration_limit_seconds: int = Field(default=45, ge=15, le=90)
```

---

## 📌 TASK 7.2 — Caption Service

File cần tạo:

```txt
backend/app/koc_studio/services/caption_service.py
```

Prompt cho AI code:

```python
# Viết CaptionService.
#
# Methods:
#
# def estimate_caption_segments(script_text: str, audio_duration: float) -> list[CaptionSegment]:
#   - Split script thành cụm ngắn 4-8 từ.
#   - Ước tính timing theo số ký tự/từ.
#   - Không để caption dài quá 42 chars/dòng.
#
# def write_srt(segments: list[CaptionSegment], output_path: Path) -> Path:
#   - Ghi file .srt đúng format.
#
# def write_ass(segments, output_path, style):
#   - Optional: ghi .ass để FFmpeg burn subtitle đẹp hơn.
#
# def validate_captions(segments):
#   - Không overlap.
#   - start < end.
#   - end cuối gần duration.
```

---

## 📌 TASK 7.3 — FFmpeg Test Video Renderer

File cần tạo:

```txt
backend/app/koc_studio/services/test_video_renderer.py
```

Prompt cho AI code:

```python
# Viết TestVideoRenderer dùng FFmpeg subprocess.
#
# Không dùng Remotion.
# Không dùng Node.js.
#
# Methods:
#
# async def render_test_video(
#   self,
#   koc: KOCProfile,
#   portrait_path: Path,
#   audio_path: Path,
#   caption_path: Path,
#   output_path: Path,
#   background_style: str,
#   caption_style: str,
# ) -> Path:
#
# FFmpeg strategy:
# - Input portrait image.
# - Loop image thành video.
# - Scale/crop thành 1080x1920.
# - Add subtle zoom/pan animation bằng zoompan filter.
# - Add blurred background nếu ảnh không fill frame.
# - Add audio.
# - Burn subtitles bằng subtitles filter.
# - Encode libx264 hoặc h264_nvenc nếu available.
#
# Yêu cầu:
# - subprocess timeout 300s.
# - Log command.
# - Nếu h264_nvenc fail thì fallback libx264.
# - Verify output file > 100KB.
# - Probe duration bằng ffprobe.
#
# Tạo helper:
# - build_ffmpeg_command(...)
# - has_nvenc() -> bool
# - ffprobe_duration(path) -> float
```

---

## 📌 TASK 7.4 — Test Video Worker

File cần tạo:

```txt
backend/app/koc_studio/workers/test_video_worker.py
```

Prompt cho AI code:

```python
# Viết Celery task tạo test video.
#
# @celery_app.task(bind=True, max_retries=2, name="workers.test_video_worker.generate_test_video")
# def generate_test_video_task(self, koc_id: str, request_data: dict):
#   return asyncio.run(_async_generate_test_video(...))
#
# async def _async_generate_test_video(koc_id, request_data):
#   - Load KOC.
#   - Require phase_2, phase_3, phase_5, phase_6 passed.
#   - Lấy portrait từ asset_paths["main_koc_reference"].
#   - Lấy sample voice hoặc generate voice từ script_text.
#   - Nếu use_confirmed_script True thì lấy test_review_script.
#   - Tạo caption.srt.
#   - Gọi TestVideoRenderer.render_test_video.
#   - Lưu manifest.
#   - Update asset_paths["koc_test_video"].
#   - Update phase_status["phase_7"] = "passed" sau khi render thành công.
```

---

## 📌 TASK 7.5 — Video API Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/video_router.py
```

Prompt cho AI code:

```python
# Router prefix="/videos", tags=["KOC Test Video"]
#
# Endpoints:
#
# POST /videos/{koc_id}/generate-test-video
#   Body: GenerateTestVideoRequest
#   Dispatch Celery task.
#   Return task_id.
#
# GET /videos/{koc_id}/status/{task_id}
#   Poll Celery status.
#
# GET /videos/{koc_id}/test-video
#   Serve koc_test_video.mp4.
#
# GET /videos/{koc_id}/manifest
#   Return latest test_video_manifest.json.
#
# POST /videos/{koc_id}/confirm-test-video
#   Body: { accepted: bool, note: str | None }
#   Nếu accepted true thì phase_7 passed.
```

---

## 📌 TASK 7.6 — Frontend VideoPreviewPanel

File cần tạo / sửa:

```txt
frontend/src/features/koc_studio/components/VideoPreviewPanel.tsx
frontend/src/features/koc_studio/hooks/useVideoPreview.ts
```

Prompt cho AI code:

```typescript
// Viết VideoPreviewPanel.
//
// Sections:
//
// 1. Readiness Checklist
//    - Visual passed?
//    - Voice passed?
//    - Script passed?
//    - Compliance passed?
//
// 2. Test Video Settings
//    - Background style select.
//    - Caption style select.
//    - Duration limit.
//
// 3. Generate Button
//    - Button "Render KOC Test Video".
//    - Poll task status.
//
// 4. Video Player
//    - HTML video player 9:16.
//    - Download button.
//
// 5. Manifest / Debug Info
//    - Duration, output path, caption path.
//
// 6. Confirm
//    - Button "KOC này đã sẵn sàng dùng cho AFF video".
```

---

## 📌 TASK 7.7 — Tests Phase 7

Prompt cho AI code:

```python
# Tests Phase 7.
#
# Test 1: test_caption_segments_no_overlap
# Test 2: test_srt_output_format_valid
# Test 3: test_ffmpeg_command_contains_1080x1920
# Test 4: test_nvenc_fallback_to_libx264
# Test 5: test_generate_test_video_requires_previous_phases
# Test 6: test_manifest_saved_after_render
```

---

## 🗓️ TIMELINE PHASE 7

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 7.1 Schemas | `schemas.py` | 45m | Thấp |
| 7.2 Caption service | `caption_service.py` | 1.5h | Trung bình |
| 7.3 FFmpeg renderer | `test_video_renderer.py` | 3h | Cao |
| 7.4 Worker | `test_video_worker.py` | 1.5h | Trung bình |
| 7.5 Router | `video_router.py` | 1h | Thấp |
| 7.6 Frontend panel | `VideoPreviewPanel.tsx` | 2.5h | Trung bình |
| 7.7 Tests | test files | 2h | Trung bình |
| Tổng |  | ~12.5h |  |

---

# 🧩 PHASE 8 — FINAL READINESS / KOC PACKAGE EXPORT

## 🎯 Mục tiêu Phase 8

Phase 8 đóng gói KOC thành một “KOC package” có thể tái sử dụng cho nhiều chiến dịch AFF.

KOC Package là tài sản cốt lõi của app. Sau khi tạo xong, user có thể chọn KOC này để tạo video bán hàng cho nhiều sản phẩm khác nhau.

## ✅ Output cuối Phase 8

- `koc_package.json`
- `assets/portrait.png`
- `assets/sample_voice.mp3`
- `assets/koc_test_video.mp4`
- `sales/sales_brain.json`
- `scripts/test_review_script.json`
- `compliance/compliance_report.json`
- `phase_status["phase_8"] = "passed"`
- KOC status = `ready_for_aff_video`

---

## 📌 TASK 8.1 — KOC Package Schema

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm KOC Package schemas.
#
# class KOCPackage(BaseModel):
#   koc_id: UUID
#   name: str
#   market: str
#   niche: str
#   identity: dict
#   visual: dict
#   voice: dict
#   speaking_style: dict
#   sales_brain: dict
#   compliance_rules: dict
#   test_video: dict
#   asset_paths: dict
#   version: str = "1.0.0"
#   created_at: datetime
#
# class ExportKOCPackageResponse(BaseModel):
#   koc_id: UUID
#   package_path: str
#   zip_path: str | None = None
#   ready: bool
#   missing_items: list[str]
```

---

## 📌 TASK 8.2 — KOCPackageService

File cần tạo:

```txt
backend/app/koc_studio/services/koc_package_service.py
```

Prompt cho AI code:

```python
# Viết KOCPackageService.
#
# Methods:
#
# async def build_package(db, koc_id: UUID) -> KOCPackage:
#   - Load KOC.
#   - Check readiness:
#       phase_1 tới phase_7 passed.
#       main portrait exists.
#       sample_voice.mp3 exists.
#       sales_brain.json exists.
#       test_review_script exists.
#       compliance_report passed.
#       koc_test_video.mp4 exists.
#   - Nếu thiếu thì return missing_items.
#   - Build KOCPackage object.
#   - Save data/kocs/{koc_id}/koc_package.json.
#   - Update phase_8 passed.
#
# async def export_package_zip(db, koc_id: UUID) -> Path:
#   - Zip toàn bộ KOC package.
#   - Include only safe assets.
#   - Exclude temp files, debug screenshots, raw cookies/session.
#
# async def validate_package(db, koc_id: UUID) -> dict:
#   - Return ready bool + missing_items + warnings.
```

---

## 📌 TASK 8.3 — Package Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/package_router.py
```

Prompt cho AI code:

```python
# Router prefix="/packages", tags=["KOC Package"]
#
# Endpoints:
#
# POST /packages/{koc_id}/build
#   Build koc_package.json.
#
# GET /packages/{koc_id}/readiness
#   Validate readiness.
#
# GET /packages/{koc_id}/download-json
#   Download koc_package.json.
#
# GET /packages/{koc_id}/download-zip
#   Export zip và trả FileResponse.
#
# POST /packages/{koc_id}/mark-ready
#   Nếu package valid thì update status ready_for_aff_video.
```

---

## 📌 TASK 8.4 — Frontend FinalReadinessPanel

File cần tạo:

```txt
frontend/src/features/koc_studio/components/FinalReadinessPanel.tsx
```

Prompt cho AI code:

```typescript
// Viết FinalReadinessPanel.
//
// Sections:
//
// 1. Phase Checklist
//    - Phase 1 đến Phase 8.
//    - Passed / pending / failed.
//
// 2. Asset Checklist
//    - Portrait.
//    - Voice sample.
//    - Speaking style.
//    - Sales brain.
//    - Script.
//    - Compliance report.
//    - Test video.
//
// 3. Build Package Button
//    - Gọi POST /packages/{kocId}/build.
//
// 4. Download Buttons
//    - Download JSON.
//    - Download ZIP.
//
// 5. Ready State
//    - Big success card: "KOC đã sẵn sàng tạo video AFF".
//    - Button: "Tạo campaign video đầu tiên".
```

---

## 📌 TASK 8.5 — Tests Phase 8

Prompt cho AI code:

```python
# Tests Phase 8.
#
# Test 1: test_package_readiness_missing_assets
# Test 2: test_build_package_success
# Test 3: test_export_zip_excludes_session_files
# Test 4: test_mark_ready_requires_valid_package
```

---

## 🗓️ TIMELINE PHASE 8

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 8.1 Schemas | `schemas.py` | 45m | Thấp |
| 8.2 Service | `koc_package_service.py` | 2h | Trung bình |
| 8.3 Router | `package_router.py` | 1h | Thấp |
| 8.4 Frontend | `FinalReadinessPanel.tsx` | 2h | Trung bình |
| 8.5 Tests | test files | 1.5h | Thấp |
| Tổng |  | ~7.25h |  |

---

# 🚀 PHASE 9 — AFFILIATE CAMPAIGN VIDEO PIPELINE

## 🎯 Mục tiêu Phase 9

Sau khi KOC đã sẵn sàng, Phase 9 mới bước vào phần user thực sự cần: tạo video affiliate bán hàng từ product link hoặc ảnh sản phẩm.

Input:

- Link sản phẩm hoặc ảnh sản phẩm.
- Chọn KOC đã ready.
- Chọn platform, duration, style.

Output:

- Video AFF 30–60 giây có hook, buyer pain, trust, CTA.
- Các clip scene được tạo từ Google Flow / Grok image-to-video.
- FFmpeg ghép video, voice, subtitle, CTA, product overlay.

## ✅ Output cuối Phase 9

- `campaign_manifest.json`
- `product_master.png`
- `scene_plan.json`
- `image_prompts.json`
- `video_prompts.json`
- `clips/*.mp4`
- `voiceover.mp3`
- `subtitles.srt`
- `final_aff_video.mp4`

---

## 📌 TASK 9.1 — Campaign Data Models

File cần tạo:

```txt
backend/app/koc_studio/models/campaign.py
```

Prompt cho AI code:

```python
# Viết SQLAlchemy model AffiliateCampaign.
#
# __tablename__ = "affiliate_campaigns"
#
# columns:
# - id UUID primary key
# - koc_id UUID foreign key koc_profiles.id
# - product_name String(200)
# - product_url Text nullable
# - product_image_path Text nullable
# - product_master_path Text nullable
# - platform String(50)
# - duration_seconds Integer
# - status String(50) default "draft"
# - product_info JSONB default dict
# - scene_plan JSONB default dict
# - asset_paths JSONB default dict
# - render_report JSONB default dict
# - created_at DateTime
# - updated_at DateTime
```

File cần sửa:

```txt
backend/app/koc_studio/models/schemas.py
```

Prompt cho AI code:

```python
# Thêm Campaign schemas:
#
# class CreateCampaignRequest(BaseModel):
#   koc_id: UUID
#   product_name: str
#   product_url: str | None = None
#   platform: Literal["tiktok", "shopee", "reels", "youtube_shorts"] = "tiktok"
#   duration_seconds: int = Field(default=45, ge=15, le=90)
#   campaign_goal: Literal["click", "conversion", "trust", "education"] = "click"
#   style_hint: str | None = None
#
# class CampaignResponse(BaseModel):
#   id: UUID
#   koc_id: UUID
#   product_name: str
#   status: str
#   product_info: dict
#   scene_plan: dict
#   asset_paths: dict
#   render_report: dict
#   created_at: datetime
#
# class CampaignScene(BaseModel):
#   index: int
#   role: Literal["hook", "pain", "product", "demo", "trust", "objection", "cta"]
#   duration_seconds: float
#   voice_text: str
#   visual_description: str
#   image_prompt: str | None = None
#   video_prompt: str | None = None
#   required_assets: list[str]
#   risk_notes: list[str] = []
#
# class CampaignScenePlan(BaseModel):
#   campaign_id: UUID
#   total_duration_seconds: float
#   scenes: list[CampaignScene]
#   full_voiceover_script: str
#   cta_text: str
#   compliance_notes: list[str]
```

---

## 📌 TASK 9.2 — Product Ingestion Service

File cần tạo:

```txt
backend/app/koc_studio/services/product_ingestion_service.py
```

Prompt cho AI code:

```python
# Viết ProductIngestionService.
#
# Mục tiêu:
# - Nhận product URL hoặc image upload.
# - Trích xuất product info.
# - Tạo product_master.png dùng xuyên suốt campaign.
#
# Methods:
#
# async def ingest_product_url(url: str) -> ProductInfo:
#   - Dùng Playwright Python mở URL.
#   - Extract title, price, images, description, key bullet nếu có.
#   - Không scrape quá sâu.
#   - Screenshot product page nếu cần.
#   - Return ProductInfo với evidence source_type="product_page".
#
# async def save_uploaded_product_image(file: UploadFile, campaign_id: UUID) -> Path:
#   - Validate image type.
#   - Save vào data/campaigns/{campaign_id}/product/original.png.
#
# async def create_product_master(image_path: Path) -> Path:
#   - Remove background nếu có tool local/API.
#   - Nếu chưa có remove background thật, implement fallback:
#       copy original thành product_master.png
#       ghi warning vào render_report.
#   - Output luôn là PNG.
#
# async def build_product_evidence(product_info: ProductInfo) -> list[ProductEvidence]
#   - Convert extracted fields thành evidence.
```

---

## 📌 TASK 9.3 — Campaign Scene Planner

File cần tạo:

```txt
backend/app/koc_studio/prompts/campaign_scene_plan.j2
backend/app/koc_studio/services/campaign_planner_service.py
```

Prompt template:

```jinja
You are an expert TikTok Shop affiliate video director.

Create a scene-by-scene plan for a short affiliate video.

KOC Package:
{{ koc_package_json }}

Product Info:
{{ product_info_json }}

Sales Brain:
{{ sales_brain_json }}

Campaign Settings:
- Platform: {{ platform }}
- Duration: {{ duration_seconds }} seconds
- Goal: {{ campaign_goal }}
- Style hint: {{ style_hint or "native TikTok product review" }}

Return valid JSON only:

{
  "total_duration_seconds": 45,
  "full_voiceover_script": "...",
  "cta_text": "...",
  "compliance_notes": ["..."],
  "scenes": [
    {
      "index": 1,
      "role": "hook | pain | product | demo | trust | objection | cta",
      "duration_seconds": 5,
      "voice_text": "...",
      "visual_description": "...",
      "required_assets": ["koc_reference", "product_master"],
      "risk_notes": []
    }
  ]
}

Rules:
- Use 5-8 scenes for 30-60s.
- Each scene must have one clear purpose.
- Do not fake physical ownership of product unless user provides proof.
- Use product_master consistently.
- KOC identity must stay consistent.
- CTA must be clear but not spammy.
```

Prompt cho service:

```python
# Viết CampaignPlannerService.
#
# async def create_scene_plan(db, campaign_id: UUID) -> CampaignScenePlan:
#   - Load campaign.
#   - Load KOC package.
#   - Load product_info.
#   - Render campaign_scene_plan.j2.
#   - Gemini JSON mode.
#   - Parse CampaignScenePlan.
#   - Validate:
#       scene count 4-10.
#       total duration close to requested.
#       mỗi scene có voice_text và visual_description.
#       không dùng fake proof.
#   - Save scene_plan.json.
#   - Update campaign.status = "scene_planned".
```

---

## 📌 TASK 9.4 — Image Prompt Generator cho từng Scene

File cần tạo:

```txt
backend/app/koc_studio/prompts/scene_image_prompt.j2
backend/app/koc_studio/services/scene_prompt_service.py
```

Prompt cho AI code:

```python
# Viết ScenePromptService.
#
# async def generate_image_prompts(db, campaign_id: UUID) -> list[dict]:
#   - Load scene_plan.
#   - Với mỗi scene, tạo image_prompt cho Google Flow.
#   - Prompt phải giữ:
#       KOC appearance consistent.
#       product_master consistent.
#       vertical 9:16 composition.
#       room for subtitles.
#       no text baked into image unless necessary.
#   - Save image_prompts.json.
#
# async def generate_video_prompts(db, campaign_id: UUID) -> list[dict]:
#   - Với mỗi scene image, tạo prompt cho Grok image-to-video.
#   - Prompt mô tả camera motion, action, product interaction.
#   - Không thay đổi product shape.
#   - Không mutate KOC face.
#   - Save video_prompts.json.
```

---

## 📌 TASK 9.5 — Google Flow Image Worker cho Campaign Scenes

File cần tạo:

```txt
backend/app/koc_studio/workers/campaign_flow_worker.py
```

Prompt cho AI code:

```python
# Viết Celery worker tạo scene images bằng Google Flow.
#
# Tái sử dụng logic Phase 2 nhưng output vào:
# data/campaigns/{campaign_id}/images/scene_{index}.png
#
# Requirements:
# - Load Google session.
# - Với mỗi image_prompt:
#   - Generate image.
#   - Save PNG.
#   - Verify size > 10KB.
# - Nếu fail scene nào:
#   - Retry scene đó tối đa 2 lần.
#   - Nếu vẫn fail thì mark scene status failed.
# - Return list scene image paths.
# - Update campaign.asset_paths["scene_images"].
# - campaign.status = "images_generated" nếu tất cả pass.
```

---

## 📌 TASK 9.6 — Grok Image-to-Video Worker

File cần tạo:

```txt
backend/scripts/auth_generator_grok.py
backend/app/koc_studio/workers/grok_worker.py
```

Prompt cho auth generator:

```python
# Viết scripts/auth_generator_grok.py tương tự Google auth generator.
#
# Workflow:
# - Mở browser headful.
# - User login Grok/X thủ công.
# - Navigate tới Grok image/video tool URL.
# - Verify login.
# - Save storage_state scripts/storage_grok.json.
```

Prompt cho worker:

```python
# Viết Grok worker tạo video clip từ image.
#
# @celery_app.task(name="workers.grok_worker.generate_scene_clips")
# def generate_scene_clips_task(campaign_id: str):
#   return asyncio.run(_async_generate_scene_clips(campaign_id))
#
# async def _async_generate_scene_clips(campaign_id):
#   - Load campaign.
#   - Load scene_images và video_prompts.
#   - Mở Grok bằng Playwright storage_grok.json.
#   - Với mỗi scene:
#       upload scene image.
#       paste video prompt.
#       set duration nếu UI hỗ trợ.
#       click generate.
#       wait video result.
#       download mp4.
#       save data/campaigns/{id}/clips/scene_{index}.mp4.
#   - Verify mỗi clip > 100KB.
#   - Update campaign.asset_paths["scene_clips"].
#   - status = "clips_generated".
#
# Defensive selectors giống Phase 2:
# - upload input fallback.
# - textarea/contenteditable fallback.
# - generate button fallback.
# - video download fallback: href download, blob fetch, screen recording fallback nếu cần.
```

---

## 📌 TASK 9.7 — Campaign Voiceover + Subtitle

File cần tạo:

```txt
backend/app/koc_studio/services/campaign_audio_service.py
```

Prompt cho AI code:

```python
# Viết CampaignAudioService.
#
# async def generate_campaign_voiceover(db, campaign_id: UUID) -> Path:
#   - Load KOC voice_config.
#   - Load scene_plan.full_voiceover_script.
#   - Gọi VoiceService.synthesize_omnivoice.
#   - Save data/campaigns/{id}/audio/voiceover.mp3.
#
# async def generate_campaign_subtitles(db, campaign_id: UUID) -> Path:
#   - Dựa vào scene_plan.scenes voice_text + duration.
#   - Generate SRT hoặc ASS.
#   - Save data/campaigns/{id}/subtitles/subtitles.srt.
```

---

## 📌 TASK 9.8 — FFmpeg Final Campaign Renderer

File cần tạo:

```txt
backend/app/koc_studio/services/campaign_renderer.py
```

Prompt cho AI code:

```python
# Viết CampaignRenderer.
#
# async def render_final_video(db, campaign_id: UUID) -> Path:
#   - Load clips/*.mp4 theo đúng scene index.
#   - Normalize tất cả clip về:
#       1080x1920
#       30fps
#       yuv420p
#       audio none
#   - Concatenate clips.
#   - Add voiceover.mp3.
#   - Burn subtitles.
#   - Add CTA overlay ở 3-5 giây cuối.
#   - Add product overlay nếu cần.
#   - Encode h264_nvenc nếu có, fallback libx264.
#   - Save final_aff_video.mp4.
#   - Generate render_report:
#       duration
#       resolution
#       file_size
#       clips_count
#       warnings
#   - Update campaign.status = "completed".
```

---

## 📌 TASK 9.9 — Campaign API Router

File cần tạo:

```txt
backend/app/koc_studio/api/v1/campaign_router.py
```

Prompt cho AI code:

```python
# Router prefix="/campaigns", tags=["Affiliate Campaigns"]
#
# Endpoints:
#
# POST /campaigns/
#   Create campaign.
#
# POST /campaigns/{campaign_id}/upload-product-image
#   Upload product image.
#
# POST /campaigns/{campaign_id}/ingest-product
#   Extract product URL info + create product_master.
#
# POST /campaigns/{campaign_id}/plan-scenes
#   Create scene plan.
#
# POST /campaigns/{campaign_id}/generate-images
#   Dispatch Google Flow worker.
#
# POST /campaigns/{campaign_id}/generate-clips
#   Dispatch Grok worker.
#
# POST /campaigns/{campaign_id}/generate-audio
#   Generate voiceover + subtitles.
#
# POST /campaigns/{campaign_id}/render-final
#   Dispatch final render.
#
# GET /campaigns/{campaign_id}/status
#   Return status + asset paths + task statuses.
#
# GET /campaigns/{campaign_id}/download
#   Return final_aff_video.mp4.
```

---

## 📌 TASK 9.10 — Frontend Campaign Builder

File cần tạo:

```txt
frontend/src/features/campaigns/pages/CampaignCreatePage.tsx
frontend/src/features/campaigns/components/CampaignWizard.tsx
frontend/src/features/campaigns/components/ProductInputStep.tsx
frontend/src/features/campaigns/components/ScenePlanStep.tsx
frontend/src/features/campaigns/components/AssetGenerationStep.tsx
frontend/src/features/campaigns/components/FinalRenderStep.tsx
```

Prompt cho AI code:

```typescript
// Viết Campaign Builder dạng wizard.
//
// Step 1: Select KOC
// - Chỉ list KOC ready_for_aff_video.
//
// Step 2: Product Input
// - Product URL input.
// - Upload product image.
// - Product name/category.
// - Button "Tạo product_master".
//
// Step 3: Campaign Settings
// - Platform.
// - Duration.
// - Goal.
// - Style hint.
//
// Step 4: Scene Plan
// - Button "AI lập scene plan".
// - Timeline view scene by scene.
// - Cho edit voice_text, visual_description.
//
// Step 5: Generate Images
// - Button "Tạo ảnh từng scene".
// - Grid preview scene images.
// - Button regenerate từng scene.
// - Button regenerate all.
//
// Step 6: Generate Video Clips
// - Button "Tạo video từng scene".
// - Preview clip từng scene.
// - Regenerate từng clip.
//
// Step 7: Audio + Subtitle
// - Generate voiceover.
// - Preview audio.
// - Preview subtitle text.
//
// Step 8: Final Render
// - Render final video.
// - Video player.
// - Download button.
//
// UX:
// - Mỗi step có status: pending/running/success/failed.
// - Cho chạy từng scene riêng hoặc tất cả.
// - Có retry button cho failed scene.
```

---

## 🗓️ TIMELINE PHASE 9

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 9.1 Campaign models | models/schemas | 2h | Trung bình |
| 9.2 Product ingestion | `product_ingestion_service.py` | 3h | Cao |
| 9.3 Scene planner | planner service + prompt | 3h | Cao |
| 9.4 Scene prompts | prompt service | 2h | Trung bình |
| 9.5 Google Flow worker | campaign worker | 4h | Cao |
| 9.6 Grok worker | grok worker | 5h | Rất cao |
| 9.7 Audio/subtitle | campaign audio service | 2h | Trung bình |
| 9.8 Final renderer | campaign renderer | 4h | Cao |
| 9.9 API router | campaign_router.py | 2h | Trung bình |
| 9.10 Frontend wizard | campaign pages/components | 6h | Cao |
| Tổng |  | ~33h |  |

---

# 📈 PHASE 10 — SCALE, BATCH GENERATION, QA, ANALYTICS

## 🎯 Mục tiêu Phase 10

Phase 10 biến app từ tool tạo 1 video thành hệ thống có thể tạo nhiều video AFF, nhiều biến thể, kiểm tra chất lượng, tối ưu hook, và chuẩn bị hướng dài hạn thành all-in-one AFF tool.

## ✅ Output cuối Phase 10

- Batch campaign generation.
- Variant generation: 3–10 scripts/hooks/video versions.
- QA gate cho script/visual/audio/video.
- Render queue dashboard.
- Analytics input thủ công: views, CTR, CVR, orders.
- AI learning loop: đề xuất hook/CTA tốt hơn.

---

## 📌 TASK 10.1 — Batch Generation Model

File cần tạo:

```txt
backend/app/koc_studio/models/batch.py
```

Prompt cho AI code:

```python
# Viết BatchJob model.
#
# __tablename__ = "batch_jobs"
#
# columns:
# - id UUID primary key
# - koc_id UUID nullable
# - name String
# - job_type String: campaign_batch | script_variants | hook_test | render_batch
# - input_config JSONB
# - status String
# - progress JSONB
# - result JSONB
# - created_at
# - updated_at
```

---

## 📌 TASK 10.2 — Variant Engine

File cần tạo:

```txt
backend/app/koc_studio/services/variant_service.py
```

Prompt cho AI code:

```python
# Viết VariantService.
#
# async def generate_script_variants(campaign_id, count=5):
#   - Tạo nhiều hook variants.
#   - Tạo nhiều CTA variants.
#   - Giữ product facts không đổi.
#   - Save variants/scripts/*.json.
#
# async def generate_scene_variants(campaign_id, scene_index, count=3):
#   - Tạo nhiều visual direction cho 1 scene.
#
# async def select_best_variant_by_score(variants):
#   - Score bằng ScriptScoreReport + compliance.
#   - Chọn variant tốt nhất.
```

---

## 📌 TASK 10.3 — QA Gate Service

File cần tạo:

```txt
backend/app/koc_studio/services/qa_gate_service.py
```

Prompt cho AI code:

```python
# Viết QAGateService.
#
# QA gates:
#
# 1. Script QA:
#    - Hook có trong 3 giây đầu không?
#    - CTA có rõ không?
#    - Claim có safe không?
#
# 2. Visual QA:
#    - Ảnh scene có tồn tại không?
#    - Kích thước tối thiểu?
#    - Không bị quá nhỏ file?
#
# 3. Audio QA:
#    - Audio file tồn tại?
#    - Duration hợp lý?
#    - Không silent?
#
# 4. Video QA:
#    - Final video tồn tại?
#    - Duration đúng?
#    - Resolution 1080x1920?
#    - File size hợp lý?
#
# async def run_campaign_qa(campaign_id) -> dict:
#   - Return passed, issues, warnings, score.
```

---

## 📌 TASK 10.4 — Analytics Feedback Loop

File cần tạo:

```txt
backend/app/koc_studio/models/analytics.py
backend/app/koc_studio/services/analytics_service.py
```

Prompt cho AI code:

```python
# Viết analytics models/services.
#
# CampaignMetric:
# - campaign_id
# - views
# - clicks
# - ctr
# - orders
# - cvr
# - revenue
# - notes
#
# AnalyticsService:
#
# async def record_campaign_metrics(campaign_id, metrics):
#   - Lưu metrics.
#
# async def analyze_performance(campaign_id):
#   - Nếu CTR thấp -> gợi ý sửa hook.
#   - Nếu view tốt nhưng order thấp -> gợi ý sửa trust/CTA.
#   - Nếu watch time thấp -> gợi ý giảm intro, tăng visual motion.
#
# async def generate_next_test_suggestions(koc_id):
#   - Dựa vào campaign history.
#   - Đề xuất hook/CTA/scene style nên test tiếp.
```

---

## 📌 TASK 10.5 — Render Queue Dashboard

Prompt cho AI code:

```typescript
// Frontend RenderQueueDashboard.
//
// Hiển thị:
// - Active tasks.
// - Campaign status.
// - Per-scene progress.
// - Failed tasks.
// - Retry buttons.
// - Queue time.
// - Worker health.
//
// Components:
// - QueueOverviewCards
// - ActiveTaskTable
// - CampaignProgressTimeline
// - WorkerHealthPanel
```

---

## 🗓️ TIMELINE PHASE 10

| Task | File | Thời gian | Rủi ro |
|---|---|---:|---|
| 10.1 Batch model | `batch.py` | 1.5h | Thấp |
| 10.2 Variant engine | `variant_service.py` | 3h | Trung bình |
| 10.3 QA gate | `qa_gate_service.py` | 3h | Cao |
| 10.4 Analytics | analytics model/service | 3h | Trung bình |
| 10.5 Dashboard | frontend components | 4h | Trung bình |
| Tổng |  | ~14.5h |  |

---

# 🧭 MASTER ROADMAP SAU KHI BỔ SUNG

## Thứ tự làm đúng nhất

1. Phase 1 — KOC Core Identity.
2. Phase 2 — Visual Identity.
3. Phase 3 — Voice Identity.
4. Phase 4 — Sales Brain.
5. Phase 5 — Script Engine.
6. Phase 6 — Compliance Guard.
7. Phase 7 — KOC Test Video.
8. Phase 8 — KOC Package Export.
9. Phase 9 — Affiliate Campaign Video Pipeline.
10. Phase 10 — Scale / Batch / QA / Analytics.

## Vì sao không làm Campaign Video quá sớm?

Không nên nhảy vào Phase 9 ngay, vì nếu KOC chưa có:

- visual ổn,
- voice ổn,
- sales brain ổn,
- compliance ổn,
- script engine ổn,

thì video campaign sẽ bị lỗi dây chuyền: hình có thể đẹp nhưng voice không khớp, script không kéo click, claim dễ sai, CTA yếu, hoặc scene không có mục đích bán hàng.

## MVP nên chốt ở đâu?

MVP tốt nhất nên chốt ở Phase 8:

> Tạo được một KOC AI hoàn chỉnh, có chân dung, voice, sales brain, script test, compliance report, test video, và package export.

Sau đó mới mở Phase 9:

> Dùng KOC đó để tạo video AFF thật từ sản phẩm.

---

# ✅ CHECKLIST FINAL CHO AI VIBE CODE

Khi feed cho AI code, luôn thêm các câu này vào prompt:

```txt
Viết code hoàn chỉnh, không viết vắn tắt, không dùng TODO, không dùng ..., không mock logic chính nếu không được yêu cầu.
Mọi function phải có implementation đầy đủ.
Mọi file path phải đúng theo project structure.
Mọi API phải có request/response schema rõ ràng.
Mọi long-running task phải chạy qua Celery, không block FastAPI request.
Mọi JSON output từ LLM phải parse bằng Pydantic schema.
Mọi file asset phải verify tồn tại và size hợp lý sau khi tạo.
Mọi automation Playwright phải có fallback selector và screenshot debug khi lỗi.
Mọi FFmpeg command phải có timeout, log command, fallback encoder, ffprobe verify output.
Mọi phase phải update phase_status đúng và có readiness-check.
```

---

# 📌 TỔNG KẾT THỜI GIAN ƯỚC TÍNH TOÀN DỰ ÁN

| Phase | Nội dung | Ước tính |
|---|---|---:|
| Phase 1 | KOC Core Identity | ~13h |
| Phase 2 | Visual Identity | ~15h |
| Phase 3 | Voice Identity | ~10h |
| Phase 4 | Sales Brain | ~9.5h |
| Phase 5 | Script Engine | ~11.5h |
| Phase 6 | Compliance Guard | ~10.5h |
| Phase 7 | KOC Test Video | ~12.5h |
| Phase 8 | KOC Package Export | ~7.25h |
| Phase 9 | Affiliate Campaign Video Pipeline | ~33h |
| Phase 10 | Scale / Batch / QA / Analytics | ~14.5h |
| **Tổng** |  | **~136.75h** |

> Lưu ý: thời gian trên là thời gian implementation lý tưởng nếu AI code làm đúng và ít lỗi. Riêng Phase 2, Phase 9 có Playwright automation trên nền tảng bên thứ ba nên thực tế có thể phát sinh nhiều thời gian debug selector, session, download asset và rate-limit.


