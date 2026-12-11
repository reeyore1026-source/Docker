import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from clickstream.router import router as clickstream_router
from routers import analytics, attractions, auth, places, users

logger = logging.getLogger("backend")

app = FastAPI(
    title="지금 가도 돼? - 서울시 실시간 혼잡도 & 관광 큐레이션 API",
    version="3.0.0",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail), "code": exc.status_code},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"error": "요청 파라미터 또는 본문 형식이 올바르지 않습니다.", "code": 400},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "서버 내부 처리 중 오류가 발생했습니다.", "code": 500},
    )


@app.get("/", tags=["0. 시스템"])
def health_check():
    """서버 상태 확인"""
    return {"status": "ok", "service": "seoul-hotspot-api"}


app.include_router(clickstream_router)
app.include_router(places.router)
app.include_router(attractions.router)
app.include_router(analytics.router)
app.include_router(auth.router)
app.include_router(users.router)
