from contextlib import asynccontextmanager
import json
import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
import uvicorn

from app.core.config import settings
from app.core.security import get_subject_from_token
from app.db.database import close_mongo_connection, connect_to_mongo
from app.routes import auth, chat, notification, post, trip, user
from app.services.rate_limit_service import rate_limiter

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await connect_to_mongo()
    except Exception as exc:
        logger.warning("Application started without an active MongoDB connection: %s", exc)
    yield
    await close_mongo_connection()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()

    protected_route = (
        path.startswith(f"{settings.API_V1_PREFIX}/auth")
        or (path == f"{settings.API_V1_PREFIX}/posts/create" and method == "POST")
        or path.startswith(f"{settings.API_V1_PREFIX}/chat")
    )

    if protected_route:
        client_host = request.client.host if request.client else "anonymous"
        identifier = f"ip:{client_host}"
        authorization = request.headers.get("Authorization", "")
        if authorization.startswith("Bearer "):
            token = authorization.removeprefix("Bearer ").strip()
            if token:
                try:
                    subject = get_subject_from_token(token)
                    identifier = f"user:{subject}"
                except ValueError:
                    identifier = f"ip:{client_host}"

        scope = "auth" if path.startswith(f"{settings.API_V1_PREFIX}/auth") else "app"
        if not rate_limiter.allow(f"{scope}:{identifier}"):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"success": False, "message": "Rate limit exceeded. Please try again later."},
            )

    return await call_next(request)


@app.middleware("http")
async def success_response_middleware(request: Request, call_next):
    response = await call_next(request)

    content_type = response.headers.get("content-type", "")
    if response.status_code >= 400 or "application/json" not in content_type.lower():
        return response

    body = b""
    async for chunk in response.body_iterator:
        body += chunk

    if not body:
        payload = None
    else:
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "message": "Invalid JSON response"},
            )

    if isinstance(payload, dict) and "success" in payload and "data" in payload:
        wrapped_payload = payload
    else:
        wrapped_payload = {"success": True, "data": payload}

    headers = {
        key: value
        for key, value in response.headers.items()
        if key.lower() not in {"content-length", "content-type"}
    }
    return JSONResponse(
        status_code=response.status_code,
        content=wrapped_payload,
        headers=headers,
    )

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(chat.router, prefix=settings.API_V1_PREFIX)
app.include_router(notification.router, prefix=settings.API_V1_PREFIX)
app.include_router(post.router, prefix=settings.API_V1_PREFIX)
app.include_router(trip.router, prefix=settings.API_V1_PREFIX)
app.include_router(user.router, prefix=settings.API_V1_PREFIX)
app.include_router(chat.websocket_router)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else None
    message = first_error.get("msg", "Validation error") if first_error else "Validation error"
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"success": False, "message": message},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": message},
        headers=exc.headers,
    )


@app.exception_handler(PyMongoError)
async def database_exception_handler(_: Request, exc: PyMongoError) -> JSONResponse:
    logger.exception("Database error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "message": "Database operation failed"},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "message": "Internal server error"},
    )


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    return {"message": f"{settings.PROJECT_NAME} API is running"}


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
    )
