"""SMM panel reseller API client (toponepanel-compatible).

All endpoints are POST with form-urlencoded body and require api_id + api_key.
Configured via .env: SMM_BASE_URL, SMM_API_ID, SMM_API_KEY.

Endpoints:
  /api/balance        -> {status, msg, balance}
  /api/services       -> {status, msg, services:[{id,name,type,category,price,min,max,refill,description}]}
  /api/order          -> service,target,quantity -> {status, msg, order}
  /api/status         -> id (csv, max 50)        -> {order_status, charge, start_count, remains}
  /api/refill         -> id                       -> {refill}
  /api/refill/status  -> id                       -> {refill_status}
"""
import logging

import httpx

from . import config

logger = logging.getLogger("kodein.smm")


class SmmError(Exception):
    pass


def configured() -> bool:
    return bool(config.SMM_BASE_URL and config.SMM_API_ID and config.SMM_API_KEY)


def _base() -> str:
    return config.SMM_BASE_URL.rstrip("/")


async def _post(path: str, extra: dict | None = None) -> dict:
    if not configured():
        raise SmmError("SMM API is not configured (set SMM_API_ID / SMM_API_KEY).")
    payload = {"api_id": config.SMM_API_ID, "api_key": config.SMM_API_KEY}
    if extra:
        payload.update(extra)
    url = f"{_base()}{path}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, data=payload)
    except httpx.HTTPError as exc:
        raise SmmError(f"request to {path} failed: {exc}") from exc
    if resp.status_code != 200:
        raise SmmError(f"{path} HTTP {resp.status_code}: {resp.text[:200]}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise SmmError(f"{path} returned non-JSON: {resp.text[:200]}") from exc
    if not data.get("status", False):
        raise SmmError(data.get("msg", f"{path} failed"))
    return data


async def balance() -> float:
    data = await _post("/api/balance")
    return float(data.get("balance", 0))


async def services() -> list[dict]:
    data = await _post("/api/services")
    return data.get("services", [])


async def get_service(service_id) -> dict | None:
    """Return a single service dict from the panel, or None if not found."""
    for s in await services():
        if str(s.get("id")) == str(service_id):
            return s
    return None


async def order(service_id: int, target: str, quantity: int, **extra) -> dict:
    """Create an order. Returns the full response (contains 'order' id on success)."""
    body = {"service": service_id, "target": target, "quantity": quantity}
    body.update({k: v for k, v in extra.items() if v is not None})
    return await _post("/api/order", body)


async def status(order_id) -> dict:
    """Check one or many (comma-separated, max 50) order ids."""
    return await _post("/api/status", {"id": str(order_id)})


async def refill(order_id) -> dict:
    return await _post("/api/refill", {"id": str(order_id)})


async def refill_status(refill_id) -> dict:
    return await _post("/api/refill/status", {"id": str(refill_id)})
