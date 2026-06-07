"""Pakasir payment gateway client.

Docs: https://app.pakasir.com  (QRIS / Virtual Account link payments)

Endpoints used:
  POST /api/transactioncreate/{method}   -> create a transaction (QR string / VA)
  GET  /api/transactiondetail            -> check transaction status
  POST /api/transactioncancel            -> cancel a transaction
  POST /api/paymentsimulation            -> simulate payment (sandbox only)
"""
import asyncio
import logging

import httpx

from . import config

logger = logging.getLogger("kodein.pakasir")


class PakasirError(Exception):
    pass


def _base() -> str:
    return config.PAKASIR_BASE_URL.rstrip("/")


async def create_transaction(order_id: str, amount: int, method: str | None = None) -> dict:
    """Create a transaction. Returns the `payment` object from Pakasir.

    Key fields: amount, fee, total_payment, payment_method, payment_number
                (QR string for qris, or VA number), expired_at
    """
    method = method or config.PAKASIR_METHOD
    url = f"{_base()}/api/transactioncreate/{method}"
    payload = {
        "project": config.PAKASIR_SLUG,
        "order_id": order_id,
        "amount": amount,
        "api_key": config.PAKASIR_API_KEY,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload)
    if resp.status_code != 200:
        raise PakasirError(f"create failed [{resp.status_code}]: {resp.text}")
    data = resp.json()
    payment = data.get("payment")
    if not payment:
        raise PakasirError(f"unexpected response: {data}")
    return payment


async def transaction_detail(order_id: str, amount: int) -> dict:
    """Return the `transaction` object (includes `status`)."""
    url = f"{_base()}/api/transactiondetail"
    params = {
        "project": config.PAKASIR_SLUG,
        "amount": amount,
        "order_id": order_id,
        "api_key": config.PAKASIR_API_KEY,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, params=params)
    if resp.status_code != 200:
        raise PakasirError(f"detail failed [{resp.status_code}]: {resp.text}")
    return resp.json().get("transaction", {})


async def cancel_transaction(order_id: str, amount: int) -> bool:
    url = f"{_base()}/api/transactioncancel"
    payload = {
        "project": config.PAKASIR_SLUG,
        "order_id": order_id,
        "amount": amount,
        "api_key": config.PAKASIR_API_KEY,
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, json=payload)
        return resp.status_code == 200
    except httpx.HTTPError as exc:
        logger.warning("cancel error: %s", exc)
        return False


async def simulate_payment(order_id: str, amount: int) -> bool:
    """Sandbox only: trigger a fake successful payment to test the webhook/flow."""
    url = f"{_base()}/api/paymentsimulation"
    payload = {
        "project": config.PAKASIR_SLUG,
        "order_id": order_id,
        "amount": amount,
        "api_key": config.PAKASIR_API_KEY,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload)
    return resp.status_code == 200


async def is_completed(order_id: str, amount: int) -> bool:
    """Convenience: True if the transaction status is 'completed'."""
    try:
        tx = await transaction_detail(order_id, amount)
    except PakasirError as exc:
        logger.warning("detail check failed: %s", exc)
        return False
    return tx.get("status") == "completed"
