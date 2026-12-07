import os
import secrets
import string

import redis
from fastapi import FastAPI, HTTPException, Path
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl, field_validator

app = FastAPI(title="URL Shortener API", version="1.1.0")

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

redis_host = os.getenv("REDIS_HOST", "localhost")
redis_port = int(os.getenv("REDIS_PORT", "6379"))
redis_client = redis.Redis(
    host=redis_host,
    port=redis_port,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
    health_check_interval=30,
)

SHORT_CODE_LENGTH = 8
URL_TTL_SECONDS = 24 * 60 * 60
MAX_CODE_ATTEMPTS = 5


class URLRequest(BaseModel):
    url: HttpUrl = Field(max_length=2048)

    @field_validator("url", mode="before")
    @classmethod
    def normalize_url(cls, value):
        if isinstance(value, str) and "://" not in value:
            return "https://" + value.strip()
        return value


def generate_short_id(length: int = SHORT_CODE_LENGTH) -> str:
    """Generate an unpredictable URL-safe short code."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@app.get("/api/health")
def health_check():
    try:
        redis_client.ping()
    except redis.RedisError:
        raise HTTPException(status_code=503, detail="Storage service unavailable.")
    return {"status": "ok", "redis": "connected"}


@app.post("/api/shorten")
def shorten_url(request: URLRequest):
    target_url = str(request.url)

    try:
        for _ in range(MAX_CODE_ATTEMPTS):
            short_id = generate_short_id()
            created = redis_client.set(
                f"url:{short_id}",
                target_url,
                ex=URL_TTL_SECONDS,
                nx=True,
            )
            if created:
                return {
                    "short_code": short_id,
                    "short_url": f"/r/{short_id}",
                    "expires_in": URL_TTL_SECONDS,
                }
    except redis.RedisError:
        raise HTTPException(status_code=503, detail="Storage service unavailable.")

    raise HTTPException(status_code=503, detail="Could not allocate a short URL. Try again.")


@app.get("/r/{short_id}")
def redirect_url(short_id: str = Path(pattern=r"^[A-Za-z0-9]{8}$")):
    try:
        long_url = redis_client.get(f"url:{short_id}")
    except redis.RedisError:
        raise HTTPException(status_code=503, detail="Storage service unavailable.")

    if not long_url:
        raise HTTPException(status_code=404, detail="URL not found or expired.")

    return {"url": long_url}
