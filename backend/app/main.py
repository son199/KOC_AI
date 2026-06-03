import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import create_tables
from app.koc_studio.api.v1.router import api_router

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting up backend server...")
    try:
        await create_tables()
        logger.info("Database ready - tables initialized/verified.")
    except Exception as e:
        logger.error(f"Failed to initialize database tables: {e}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down backend server...")

app = FastAPI(
    title="AI KOC Studio API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom exception handler for request validation validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    formatted_errors = []
    for error in exc.errors():
        formatted_errors.append({
            "loc": error.get("loc"),
            "msg": error.get("msg"),
            "type": error.get("type")
        })
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Validation error",
            "errors": formatted_errors
        }
    )

# Include KOC Studio api v1 router
app.include_router(api_router, prefix="/api/v1")

# Health check
@app.get("/health", status_code=status.HTTP_200_OK, tags=["Health"])
async def health():
    return {"status": "ok", "version": "1.0.0"}
