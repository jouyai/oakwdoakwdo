"""Shared runtime state so the web admin can reach the running bot.

The Telegram Application and the FastAPI app share one event loop (see
bot.run_bot_and_web). The web panel uses `send_message` / `broadcast` here to
push Telegram messages (refund notices, broadcasts) through the live bot.
"""
import asyncio
import logging

logger = logging.getLogger("kodein.runtime")

# Set by bot.run_bot_and_web once the Application is started.
application = None
loop: asyncio.AbstractEventLoop | None = None


def bind(app, event_loop) -> None:
    global application, loop
    application = app
    loop = event_loop


async def _send(chat_id, text, **kwargs):
    if application is None:
        logger.warning("send requested but bot application not bound")
        return False
    try:
        await application.bot.send_message(chat_id, text, **kwargs)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("runtime send to %s failed: %s", chat_id, exc)
        return False


def send_message_threadsafe(chat_id, text, **kwargs) -> None:
    """Schedule a message send on the bot's event loop from any context."""
    if loop is None or application is None:
        logger.warning("send_message_threadsafe: runtime not bound")
        return
    asyncio.run_coroutine_threadsafe(_send(chat_id, text, **kwargs), loop)


async def broadcast(user_ids, text, **kwargs) -> dict:
    """Send a message to many users; returns {'sent': n, 'failed': m}."""
    sent = failed = 0
    for uid in user_ids:
        ok = await _send(uid, text, **kwargs)
        if ok:
            sent += 1
        else:
            failed += 1
        await asyncio.sleep(0.05)  # gentle pacing to respect Telegram limits
    return {"sent": sent, "failed": failed}


def broadcast_threadsafe(user_ids, text, **kwargs):
    """Schedule a broadcast on the bot loop; returns a concurrent.futures.Future."""
    if loop is None or application is None:
        logger.warning("broadcast_threadsafe: runtime not bound")
        return None
    return asyncio.run_coroutine_threadsafe(
        broadcast(list(user_ids), text, **kwargs), loop
    )
