"""
Cost guard (tiêu chí 8) — theo dõi chi phí LLM trong Redis.
"""
from datetime import date

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _daily_cost_key() -> str:
    return f"cost:daily:{date.today().isoformat()}"


def _monthly_cost_key() -> str:
    return f"cost:monthly:{date.today().strftime('%Y-%m')}"


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    if r is None:
        return

    daily_spent = float(r.get(_daily_cost_key()) or 0.0)
    monthly_spent = float(r.get(_monthly_cost_key()) or 0.0)
    if daily_spent >= settings.daily_budget_usd or monthly_spent >= settings.monthly_budget_usd:
        raise HTTPException(status_code=402, detail="LLM budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = (input_tokens / 1000.0) * PRICE_INPUT_PER_1K + (
        output_tokens / 1000.0
    ) * PRICE_OUTPUT_PER_1K
    if r is not None:
        daily_key = _daily_cost_key()
        monthly_key = _monthly_cost_key()
        pipe = r.pipeline()
        pipe.incrbyfloat(daily_key, cost)
        pipe.expire(daily_key, 172800)
        pipe.incrbyfloat(monthly_key, cost)
        pipe.expire(monthly_key, 2764800)
        pipe.execute()
    return round(cost, 8)
