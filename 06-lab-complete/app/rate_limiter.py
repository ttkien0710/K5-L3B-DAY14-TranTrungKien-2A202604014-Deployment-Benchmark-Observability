"""Rate limiting với sliding window lưu trong Redis."""
import time
import uuid
from fastapi import HTTPException

from app.config import settings
from app.redis_client import r


def check_rate_limit(key: str) -> None:
    """Giới hạn RATE_LIMIT_PER_MINUTE request trong 60 giây cho mỗi API key."""
    now = time.time()
    window_seconds = 60
    window_start = now - window_seconds
    redis_key = f"rate_limit:{key}"

    r.zremrangebyscore(redis_key, 0, window_start)
    current_count = r.zcard(redis_key)

    if current_count >= settings.rate_limit_per_minute:
        oldest = r.zrange(redis_key, 0, 0, withscores=True)
        retry_after = max(1, int(oldest[0][1] + window_seconds - now) + 1) if oldest else window_seconds
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )

    member = f"{now}:{uuid.uuid4().hex}"
    r.zadd(redis_key, {member: now})
    r.expire(redis_key, window_seconds + 5)
