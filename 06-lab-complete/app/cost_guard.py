"""Cost guard — theo dõi chi phí LLM theo ngày trong Redis."""
import time
from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _daily_cost_key() -> str:
    return f"cost_guard:daily:{time.strftime('%Y-%m-%d', time.gmtime())}"


def check_budget() -> None:
    """Gọi trước khi gọi LLM. Vượt DAILY_BUDGET_USD -> HTTP 402."""
    spent = float(r.get(_daily_cost_key()) or 0.0)
    if spent >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi sau khi gọi LLM. Cộng chi phí vào tổng ngày và trả về chi phí request."""
    cost = (
        (input_tokens / 1000.0) * PRICE_INPUT_PER_1K
        + (output_tokens / 1000.0) * PRICE_OUTPUT_PER_1K
    )
    key = _daily_cost_key()
    r.incrbyfloat(key, cost)
    r.expire(key, 86400 * 2)
    return round(cost, 8)
