"""Kodein — Telegram auto-order store bot (Rupiah / Pakasir QRIS).

Features (mirrors the reference screenshots):
  • Main menu with balance / total spent / total orders
  • Products list with stock indicator and one-tap buy
  • Deposit flow via Pakasir QRIS (auto-confirm + manual check)
  • Order history
  • Support / Notifications / Language (EN/VI) / Rent Bot
  • Admin helpers to manage products, stock and balances
"""
import asyncio
import io
import logging
import random
import string
import time
from datetime import datetime

import qrcode
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import config
from . import database as db
from . import pakasir
from .locales import TEXTS, t
from .logging_setup import setup_logging

setup_logging()
logger = logging.getLogger("kodein")

AWAIT_DEPOSIT = "await_deposit_amount"

# Tracks QR photo messages so they can be deleted on cancel/expire.
# Keys: ("dep", deposit_id) or ("pay", payment_id) -> (chat_id, message_id)
_qr_messages: dict[tuple[str, int], tuple[int, int]] = {}


async def safe_edit_text(query, *args, **kwargs) -> None:
    """edit_message_text that ignores the harmless 'message is not modified' error."""
    try:
        await query.edit_message_text(*args, **kwargs)
    except BadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        raise


async def _delete_qr_message(application: Application, key: tuple[str, int]) -> None:
    ref = _qr_messages.pop(key, None)
    if not ref:
        return
    chat_id, message_id = ref
    try:
        await application.bot.delete_message(chat_id, message_id)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Could not delete QR message %s: %s", key, exc)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def money(amount) -> str:
    """Format an integer IDR amount as 'Rp10.000'."""
    return f"{config.CURRENCY_SYMBOL}{int(round(amount)):,}".replace(",", ".")


def disp_emoji(emoji) -> str:
    """Return 'emoji ' (with trailing space) or '' so labels stay clean when empty."""
    e = (emoji or "").strip()
    return f"{e} " if e else ""


def user_lang(user_id: int) -> str:
    row = db.get_user(user_id)
    return row["language"] if row else "en"


def greeting_key() -> str:
    h = datetime.now().hour
    if h < 12:
        return "good_morning"
    if h < 18:
        return "good_afternoon"
    return "good_evening"


def gen_order_id() -> str:
    rnd = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    return f"KDN{int(time.time())}{rnd}"


def qr_png(data: str) -> io.BytesIO:
    """Render a QR string into a PNG buffer."""
    img = qrcode.make(data)
    buf = io.BytesIO()
    buf.name = "qris.png"
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


def storefront_products():
    """Active products shown to customers, optionally filtered to one category."""
    name = (config.STOREFRONT_CATEGORY or "").strip()
    if not name:
        return db.list_products()
    cat = db.get_category_by_name(name)
    if not cat:
        existing = [c["name"] for c in db.list_categories()]
        logger.warning(
            "STOREFRONT_CATEGORY=%r tidak ditemukan di database. "
            "Kategori yang ada: %s. Menu produk akan kosong sampai kategori dibuat "
            "(buat di panel admin /categories) atau kosongkan STOREFRONT_CATEGORY di .env.",
            name, existing or "(belum ada kategori)",
        )
        return []
    items = db.list_products_by_category(cat["id"], active_only=True)
    if not items:
        logger.warning(
            "Kategori %r ada (id=%s) tapi belum ada produk aktif di dalamnya. "
            "Tambahkan produk ke kategori ini lewat panel admin.",
            name, cat["id"],
        )
    return items


def mask_name(user) -> str:
    """Build a display name for the buyer, respecting privacy setting."""
    if config.NOTIFY_HIDE_BUYER:
        return "Seorang pelanggan"
    name = user["first_name"] or ""
    if user["username"]:
        return f"{name} (@{user['username']})".strip()
    return name or f"ID {user['user_id']}"


async def notify_channel_purchase(application: Application, user, product, price, method: str) -> None:
    """Post a purchase notification to the configured Telegram channel."""
    if not config.NOTIFY_CHANNEL:
        return
    emoji = disp_emoji(product["emoji"]) if product else ""
    name = product["name"] if product else "Produk"
    method_label = {"balance": "💰 Saldo", "qris": "📲 QRIS"}.get(method, method)
    text = (
        f"🎉 <b>Pembelian Baru!</b>\n\n"
        f"🛍 Produk: {emoji}<b>{name}</b>\n"
        f"💵 Harga: <b>{money(price)}</b>\n"
        f"💳 Metode: {method_label}\n"
        f"👤 Pembeli: {mask_name(user)}\n"
        f"🏬 {config.BRAND_NAME}"
    )
    try:
        await application.bot.send_message(
            config.NOTIFY_CHANNEL, text, parse_mode=ParseMode.HTML
        )
        logger.info("Posted purchase notification to channel %s", config.NOTIFY_CHANNEL)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Failed to post channel notification to %s: %s",
            config.NOTIFY_CHANNEL, exc,
        )


async def notify_admins(application: Application, text: str) -> None:
    """Send a private message to every configured admin."""
    for admin_id in config.ADMIN_IDS:
        try:
            await application.bot.send_message(admin_id, text, parse_mode=ParseMode.HTML)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to notify admin %s: %s", admin_id, exc)


async def check_low_stock(application: Application, product_id: int) -> None:
    """Alert admins once when a product's stock hits the low threshold."""
    threshold = config.LOW_STOCK_THRESHOLD
    p = db.get_product(product_id)
    if not p:
        return
    remaining = db.product_stock_count(product_id)
    if remaining <= threshold and not p["low_stock_alerted"]:
        db.set_low_stock_alerted(product_id, 1)
        state = "HABIS" if remaining == 0 else f"menipis ({remaining} tersisa)"
        await notify_admins(
            application,
            f"⚠️ <b>Stok {state}</b>\n\n"
            f"{disp_emoji(p['emoji'])}<b>{p['name']}</b>\n"
            f"📦 Sisa stok: <b>{remaining}</b>\n\n"
            f"Segera tambah stok via panel admin atau /addstock {product_id} ...",
        )


def rate_limited(context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Return True if the user is acting too fast (simple per-user throttle)."""
    now = time.monotonic()
    last = context.user_data.get("_last_action", 0)
    if now - last < config.RATE_LIMIT_SECONDS:
        return True
    context.user_data["_last_action"] = now
    return False


# --------------------------------------------------------------------------- #
# Keyboards
# --------------------------------------------------------------------------- #
def main_menu_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(t(lang, "btn_products"), callback_data="menu:products"),
                InlineKeyboardButton(t(lang, "btn_deposit"), callback_data="menu:deposit"),
                InlineKeyboardButton(t(lang, "btn_history"), callback_data="menu:history"),
            ],
            [
                InlineKeyboardButton(t(lang, "btn_support"), callback_data="menu:support"),
                InlineKeyboardButton(t(lang, "btn_notifications"), callback_data="menu:notif"),
                InlineKeyboardButton(t(lang, "btn_language"), callback_data="menu:language"),
            ],
        ]
    )


def back_kb(lang: str, target: str = "menu:home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(t(lang, "btn_back"), callback_data=target)]]
    )


def products_kb(lang: str) -> InlineKeyboardMarkup:
    rows = []
    for p in storefront_products():
        stock = db.product_stock_count(p["id"])
        tag = t(lang, "in_stock_tag") if stock > 0 else t(lang, "out_of_stock_tag")
        label = f"{tag} {disp_emoji(p['emoji'])}{p['name']} | {money(p['price'])}"
        rows.append([InlineKeyboardButton(label, callback_data=f"prod:{p['id']}")])
    rows.append(
        [
            InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:home"),
            InlineKeyboardButton(t(lang, "btn_reload"), callback_data="menu:products"),
        ]
    )
    return InlineKeyboardMarkup(rows)


# --------------------------------------------------------------------------- #
# Screen renderers
# --------------------------------------------------------------------------- #
def home_text(lang: str, user) -> str:
    greet = t(lang, greeting_key())
    name = user["first_name"] or user["username"] or "friend"
    lines = [
        f"<b>{t(lang, 'welcome_title', brand=config.BRAND_NAME)}</b>",
        "━━━━━━━━━━━━━━━━━━",
        "",
        t(lang, "greeting", greet=greet, name=name),
        t(lang, "id_line", uid=user["user_id"]),
        "",
        t(lang, "balance_line", balance=money(user["balance"])),
        t(lang, "spent_line", spent=money(user["total_spent"])),
        t(lang, "orders_line", orders=user["total_orders"]),
        "━━━━━━━━━━━━━━━━━━",
        "",
        t(lang, "contact_admin", admin=config.SUPPORT_HANDLE),
        "",
        t(lang, "choose_function"),
    ]
    return "\n".join(lines)


async def show_home(update: Update, context: ContextTypes.DEFAULT_TYPE, edit=False):
    tg = update.effective_user
    user = db.get_or_create_user(tg.id, tg.username or "", tg.first_name or "")
    lang = user["language"]
    text = home_text(lang, user)
    kb = main_menu_kb(lang)
    if edit and update.callback_query and not update.callback_query.message.photo:
        await update.callback_query.edit_message_text(
            text, reply_markup=kb, parse_mode=ParseMode.HTML
        )
    else:
        await context.bot.send_message(
            tg.id, text, reply_markup=kb, parse_mode=ParseMode.HTML
        )


# --------------------------------------------------------------------------- #
# Command handlers
# --------------------------------------------------------------------------- #
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if db.is_banned(update.effective_user.id):
        await update.message.reply_text(t(user_lang(update.effective_user.id), "banned_alert"))
        return
    context.user_data.pop(AWAIT_DEPOSIT, None)
    await show_home(update, context, edit=False)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Send /start to open the Kodein store menu.")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Global error handler.

    Silently ignores the harmless 'Message is not modified' BadRequest that
    happens when a user taps a button (e.g. Reload) and the resulting content
    is identical to what's already shown. For everything else it logs a rich,
    actionable report: who triggered it, what they did, and the full traceback.
    """
    err = context.error
    if isinstance(err, BadRequest) and "message is not modified" in str(err).lower():
        return

    # Build a context summary so you can see exactly what triggered the error.
    details = []
    if isinstance(update, Update):
        user = update.effective_user
        chat = update.effective_chat
        if user:
            uname = f"@{user.username}" if user.username else user.first_name
            details.append(f"user={user.id} ({uname})")
        if chat:
            details.append(f"chat={chat.id}")
        if update.callback_query:
            details.append(f"button='{update.callback_query.data}'")
        elif update.effective_message and update.effective_message.text:
            details.append(f"text='{update.effective_message.text[:80]}'")
    ctx = " | ".join(details) if details else "no update context"

    logger.error(
        "Unhandled %s: %s  [%s]",
        type(err).__name__, err, ctx,
        exc_info=err,
    )

    # Best-effort: let the user know something went wrong (don't crash if it fails).
    try:
        if isinstance(update, Update) and update.effective_user:
            lang = user_lang(update.effective_user.id)
            text = t(lang, "generic_error")
            if update.callback_query:
                await update.callback_query.answer(text, show_alert=True)
            elif update.effective_message:
                await update.effective_message.reply_text(text)
    except Exception:  # noqa: BLE001
        pass


# --------------------------------------------------------------------------- #
# Callback router
# --------------------------------------------------------------------------- #
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id

    # Banned users are blocked entirely
    if db.is_banned(uid):
        await query.answer(t(user_lang(uid), "banned_alert"), show_alert=True)
        return

    # Simple anti-spam throttle (skip for navigation-light callbacks is unnecessary)
    if rate_limited(context):
        await query.answer(t(user_lang(uid), "rate_limit_alert"), show_alert=False)
        return

    await query.answer()
    data = query.data
    lang = user_lang(uid)

    if data == "menu:home":
        context.user_data.pop(AWAIT_DEPOSIT, None)
        await show_home(update, context, edit=True)

    elif data == "menu:products":
        await safe_edit_text(
            query,
            f"<b>{t(lang, 'products_title')}</b>\n\n{t(lang, 'products_choose')}",
            reply_markup=products_kb(lang),
            parse_mode=ParseMode.HTML,
        )

    elif data.startswith("prod:"):
        await show_product(update, context, int(data.split(":")[1]))

    elif data.startswith("buybal:"):
        await do_buy_balance(update, context, int(data.split(":")[1]))

    elif data.startswith("buyqris:"):
        await do_buy_qris(update, context, int(data.split(":")[1]))

    elif data.startswith("paycheck:"):
        await check_product_payment(update, context, int(data.split(":")[1]))

    elif data.startswith("paycancel:"):
        await cancel_product_payment(update, context, int(data.split(":")[1]))

    elif data == "menu:deposit":
        await start_deposit(update, context)

    elif data.startswith("dep_cancel:"):
        await cancel_deposit(update, context, int(data.split(":")[1]))

    elif data.startswith("dep_check:"):
        await check_deposit(update, context, int(data.split(":")[1]))

    elif data == "menu:history":
        await show_history(update, context)

    elif data == "menu:dephistory":
        await show_deposit_history(update, context)

    elif data == "menu:support":
        await query.edit_message_text(
            f"<b>{t(lang, 'support_title')}</b>\n\n"
            f"{t(lang, 'support_body', admin=config.SUPPORT_HANDLE)}",
            reply_markup=InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton(
                        t(lang, "btn_contact_support"),
                        url=f"https://t.me/{config.SUPPORT_HANDLE}")],
                    [InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:home")],
                ]
            ),
            parse_mode=ParseMode.HTML,
        )

    elif data == "menu:notif":
        rows = []
        ch = config.NOTIFY_CHANNEL
        if isinstance(ch, str) and ch.startswith("@"):
            rows.append([InlineKeyboardButton(
                t(lang, "btn_view_channel"), url=f"https://t.me/{ch.lstrip('@')}")])
        rows.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:home")])
        body = t(lang, "notif_body_channel") if ch else t(lang, "notif_body")
        await query.edit_message_text(
            f"<b>{t(lang, 'notif_title')}</b>\n\n{body}",
            reply_markup=InlineKeyboardMarkup(rows),
            parse_mode=ParseMode.HTML,
        )

    elif data == "menu:language":
        await show_language(update, context)

    elif data.startswith("lang:"):
        new_lang = data.split(":")[1]
        db.set_language(uid, new_lang)
        await query.answer(
            t(new_lang, "lang_changed",
              flag=TEXTS[new_lang]["flag"], name=TEXTS[new_lang]["lang_name"])
        )
        await show_home(update, context, edit=True)


# --------------------------------------------------------------------------- #
# Products / buy
# --------------------------------------------------------------------------- #
async def show_product(update: Update, context: ContextTypes.DEFAULT_TYPE, pid: int):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    p = db.get_product(pid)
    if not p:
        await query.answer("Not found", show_alert=True)
        return
    user = db.get_user(query.from_user.id)
    stock = db.product_stock_count(pid)
    text = t(
        lang, "product_detail",
        emoji=disp_emoji(p["emoji"]), name=p["name"], price=money(p["price"]),
        stock=stock, balance=money(user["balance"]),
    )
    rows = []
    if stock > 0:
        rows.append([InlineKeyboardButton(t(lang, "btn_buy_balance"), callback_data=f"buybal:{pid}")])
        rows.append([InlineKeyboardButton(t(lang, "btn_buy_qris"), callback_data=f"buyqris:{pid}")])
    rows.append([InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:products")])
    await query.edit_message_text(
        text, reply_markup=InlineKeyboardMarkup(rows), parse_mode=ParseMode.HTML
    )


async def do_buy_balance(update: Update, context: ContextTypes.DEFAULT_TYPE, pid: int):
    query = update.callback_query
    uid = query.from_user.id
    lang = user_lang(uid)
    p = db.get_product(pid)
    try:
        order = db.purchase(uid, pid)
    except db.InsufficientBalance:
        user = db.get_user(uid)
        await query.edit_message_text(
            t(lang, "buy_no_balance", price=money(p["price"]), balance=money(user["balance"])),
            reply_markup=back_kb(lang, "menu:deposit"),
            parse_mode=ParseMode.HTML,
        )
        return
    except db.OutOfStock:
        await query.edit_message_text(
            t(lang, "buy_no_stock"),
            reply_markup=back_kb(lang, "menu:products"),
            parse_mode=ParseMode.HTML,
        )
        return

    user = db.get_user(uid)
    await query.edit_message_text(
        t(lang, "buy_success",
          emoji=disp_emoji(p["emoji"]), name=order["name"], price=money(order["price"]),
          balance=money(user["balance"]), content=order["content"]),
        reply_markup=back_kb(lang, "menu:products"),
        parse_mode=ParseMode.HTML,
    )
    await notify_channel_purchase(context.application, user, p, order["price"], "balance")
    await check_low_stock(context.application, pid)


async def do_buy_qris(update: Update, context: ContextTypes.DEFAULT_TYPE, pid: int):
    """Reserve a stock item and create a Pakasir QRIS payment for it."""
    query = update.callback_query
    uid = query.from_user.id
    lang = user_lang(uid)
    p = db.get_product(pid)
    if not p:
        await query.answer("Not found", show_alert=True)
        return

    item = db.reserve_stock_item(pid)
    if item is None:
        await query.edit_message_text(
            t(lang, "buy_no_stock"),
            reply_markup=back_kb(lang, "menu:products"),
            parse_mode=ParseMode.HTML,
        )
        return

    amount = int(p["price"])
    await query.edit_message_text(t(lang, "deposit_creating"))

    order_id = gen_order_id()
    try:
        payment = await pakasir.create_transaction(order_id, amount)
    except pakasir.PakasirError as exc:
        logger.error("Pakasir create (product) failed: %s", exc)
        db.release_stock_item(item["id"])
        await query.edit_message_text(
            t(lang, "deposit_error"),
            reply_markup=back_kb(lang, "menu:products"),
            parse_mode=ParseMode.HTML,
        )
        return

    total_payment = int(payment.get("total_payment", amount))
    fee = int(payment.get("fee", 0))
    method = payment.get("payment_method", config.PAKASIR_METHOD)
    payment_number = payment.get("payment_number", "")
    expires_at = int(time.time()) + config.DEPOSIT_EXPIRE_MINUTES * 60

    pay_id = db.create_product_payment(
        uid, order_id, pid, item["id"], amount, total_payment,
        method, payment_number, expires_at,
    )

    caption = (
        f"{disp_emoji(p['emoji'])}<b>{p['name']}</b>\n"
        + t(lang, "qris_info",
            order_id=order_id, amount=money(amount), fee=money(fee),
            total=money(total_payment), minutes=config.DEPOSIT_EXPIRE_MINUTES)
    )
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(t(lang, "btn_i_paid"), callback_data=f"paycheck:{pay_id}")],
            [InlineKeyboardButton(t(lang, "btn_cancel_deposit"), callback_data=f"paycancel:{pay_id}")],
        ]
    )
    try:
        await query.message.delete()
    except Exception:
        pass
    sent = await context.bot.send_photo(
        uid, photo=qr_png(payment_number), caption=caption,
        reply_markup=kb, parse_mode=ParseMode.HTML,
    )
    _qr_messages[("pay", pay_id)] = (sent.chat_id, sent.message_id)
    context.application.create_task(poll_product_payment(context.application, pay_id))


async def poll_product_payment(application: Application, pay_id: int) -> None:
    while True:
        await asyncio.sleep(config.POLL_INTERVAL_SECONDS)
        pay = db.get_product_payment(pay_id)
        if not pay or pay["status"] != "pending":
            return
        if time.time() > pay["expires_at"]:
            db.set_product_payment_status(pay_id, "expired")
            db.release_stock_item(pay["stock_id"])
            await _delete_qr_message(application, ("pay", pay_id))
            return
        try:
            paid = await pakasir.is_completed(pay["order_id"], pay["amount"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("product poll error: %s", exc)
            continue
        if paid:
            await deliver_product_payment(application, pay_id)
            return


async def deliver_product_payment(application: Application, pay_id: int) -> None:
    """Finalize a paid QRIS product purchase and deliver the item (idempotent)."""
    pay = db.get_product_payment(pay_id)
    if not pay or pay["status"] == "completed":
        return
    db.set_product_payment_status(pay_id, "completed")
    order = db.finalize_paid_order(pay["user_id"], pay["product_id"], pay["stock_id"])
    user = db.get_user(pay["user_id"])
    lang = user["language"]
    p = db.get_product(pay["product_id"])
    emoji = disp_emoji(p["emoji"]) if p else ""
    await _delete_qr_message(application, ("pay", pay_id))
    await application.bot.send_message(
        pay["user_id"],
        t(lang, "buy_success_qris",
          emoji=emoji, name=order["name"], price=money(order["price"]),
          content=order["content"]),
        parse_mode=ParseMode.HTML,
    )
    await notify_channel_purchase(application, user, p, order["price"], "qris")
    await check_low_stock(application, pay["product_id"])


async def check_product_payment(update: Update, context: ContextTypes.DEFAULT_TYPE, pay_id: int):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    pay = db.get_product_payment(pay_id)
    if not pay:
        await query.answer("Not found", show_alert=True)
        return
    if pay["status"] == "completed":
        await query.answer("✅")
        return
    if time.time() > pay["expires_at"]:
        db.set_product_payment_status(pay_id, "expired")
        db.release_stock_item(pay["stock_id"])
        await query.answer(t(lang, "deposit_expired"), show_alert=True)
        _qr_messages.pop(("pay", pay_id), None)
        try:
            await query.message.delete()
        except Exception:
            pass
        return
    paid = await pakasir.is_completed(pay["order_id"], pay["amount"])
    if paid:
        await deliver_product_payment(context.application, pay_id)
    else:
        await query.answer(t(lang, "deposit_pending"), show_alert=True)


async def cancel_product_payment(update: Update, context: ContextTypes.DEFAULT_TYPE, pay_id: int):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    pay = db.get_product_payment(pay_id)
    if pay and pay["status"] == "pending":
        await pakasir.cancel_transaction(pay["order_id"], pay["amount"])
        db.set_product_payment_status(pay_id, "cancelled")
        db.release_stock_item(pay["stock_id"])
    _qr_messages.pop(("pay", pay_id), None)
    # Remove the QR photo message entirely
    try:
        await query.message.delete()
    except Exception:
        pass
    await context.bot.send_message(query.from_user.id, t(lang, "deposit_cancelled"))
    await show_home(update, context, edit=False)


# --------------------------------------------------------------------------- #
# Deposit flow (Pakasir QRIS)
# --------------------------------------------------------------------------- #
async def start_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    context.user_data[AWAIT_DEPOSIT] = True
    await query.edit_message_text(
        f"<b>{t(lang, 'deposit_title')}</b>\n\n"
        f"{t(lang, 'deposit_prompt')}\n\n"
        f"{t(lang, 'deposit_min', min=money(config.MIN_DEPOSIT))}",
        reply_markup=back_kb(lang),
        parse_mode=ParseMode.HTML,
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the deposit amount input."""
    if not context.user_data.get(AWAIT_DEPOSIT):
        return
    uid = update.effective_user.id
    lang = user_lang(uid)
    raw = update.message.text.strip().replace(".", "").replace(",", "").replace(" ", "")
    if not raw.isdigit():
        await update.message.reply_text(t(lang, "deposit_invalid"))
        return

    amount = int(raw)
    if amount < config.MIN_DEPOSIT:
        await update.message.reply_text(
            t(lang, "deposit_too_low", min=money(config.MIN_DEPOSIT))
        )
        return

    context.user_data.pop(AWAIT_DEPOSIT, None)
    status_msg = await update.message.reply_text(t(lang, "deposit_creating"))

    order_id = gen_order_id()
    try:
        payment = await pakasir.create_transaction(order_id, amount)
    except pakasir.PakasirError as exc:
        logger.error("Pakasir create failed: %s", exc)
        await status_msg.edit_text(t(lang, "deposit_error"))
        return

    total_payment = int(payment.get("total_payment", amount))
    fee = int(payment.get("fee", 0))
    method = payment.get("payment_method", config.PAKASIR_METHOD)
    payment_number = payment.get("payment_number", "")
    expires_at = int(time.time()) + config.DEPOSIT_EXPIRE_MINUTES * 60

    dep_id = db.create_deposit(
        uid, order_id, amount, total_payment, method, payment_number, expires_at
    )

    caption = t(
        lang, "qris_info",
        order_id=order_id, amount=money(amount), fee=money(fee),
        total=money(total_payment), minutes=config.DEPOSIT_EXPIRE_MINUTES,
    )
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(t(lang, "btn_i_paid"), callback_data=f"dep_check:{dep_id}")],
            [InlineKeyboardButton(t(lang, "btn_cancel_deposit"), callback_data=f"dep_cancel:{dep_id}")],
        ]
    )

    try:
        await status_msg.delete()
    except Exception:
        pass

    sent = await context.bot.send_photo(
        uid,
        photo=qr_png(payment_number),
        caption=caption,
        reply_markup=kb,
        parse_mode=ParseMode.HTML,
    )
    _qr_messages[("dep", dep_id)] = (sent.chat_id, sent.message_id)

    # Launch background auto-confirm poller
    context.application.create_task(
        poll_deposit(context.application, dep_id)
    )


async def poll_deposit(application: Application, dep_id: int) -> None:
    """Poll Pakasir until the deposit is paid, expired, or cancelled."""
    while True:
        await asyncio.sleep(config.POLL_INTERVAL_SECONDS)
        dep = db.get_deposit(dep_id)
        if not dep or dep["status"] != "pending":
            return
        if time.time() > dep["expires_at"]:
            db.set_deposit_status(dep_id, "expired")
            await _delete_qr_message(application, ("dep", dep_id))
            return
        try:
            paid = await pakasir.is_completed(dep["order_id"], dep["amount"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("poll error: %s", exc)
            continue
        if paid:
            await credit_deposit(application, dep_id)
            return


async def check_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE, dep_id: int):
    """Manual check triggered by the user button."""
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    dep = db.get_deposit(dep_id)
    if not dep:
        await query.answer("Not found", show_alert=True)
        return
    if dep["status"] == "completed":
        await query.answer("✅", show_alert=False)
        return
    if time.time() > dep["expires_at"]:
        db.set_deposit_status(dep_id, "expired")
        await query.answer(t(lang, "deposit_expired"), show_alert=True)
        _qr_messages.pop(("dep", dep_id), None)
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    paid = await pakasir.is_completed(dep["order_id"], dep["amount"])
    if paid:
        await credit_deposit(context.application, dep_id)
    else:
        await query.answer(t(lang, "deposit_pending"), show_alert=True)


async def cancel_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE, dep_id: int):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    dep = db.get_deposit(dep_id)
    if dep and dep["status"] == "pending":
        await pakasir.cancel_transaction(dep["order_id"], dep["amount"])
        db.set_deposit_status(dep_id, "cancelled")
    context.user_data.pop(AWAIT_DEPOSIT, None)
    _qr_messages.pop(("dep", dep_id), None)
    try:
        await query.message.delete()
    except Exception:
        pass
    await context.bot.send_message(query.from_user.id, t(lang, "deposit_cancelled"))
    await show_home(update, context, edit=False)


async def credit_deposit(application: Application, dep_id: int) -> None:
    """Mark a deposit completed (idempotent) and credit the balance."""
    dep = db.get_deposit(dep_id)
    if not dep or dep["status"] == "completed":
        return
    db.set_deposit_status(dep_id, "completed")
    db.add_balance(dep["user_id"], dep["amount"])
    logger.info(
        "Deposit credited: dep_id=%s user=%s amount=%s order=%s",
        dep_id, dep["user_id"], dep["amount"], dep["order_id"],
    )
    await _delete_qr_message(application, ("dep", dep_id))
    user = db.get_user(dep["user_id"])
    lang = user["language"]
    await application.bot.send_message(
        dep["user_id"],
        t(lang, "deposit_done", amount=money(dep["amount"]), balance=money(user["balance"])),
    )


# --------------------------------------------------------------------------- #
# History / language
# --------------------------------------------------------------------------- #
async def show_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    orders = db.list_orders(query.from_user.id)
    header = f"<b>{t(lang, 'history_title')}</b>\n\n"
    if not orders:
        body = t(lang, "history_empty")
    else:
        items = []
        for o in orders:
            p = db.get_product(o["product_id"])
            emoji = disp_emoji(p["emoji"]) if p else ""
            tag = " ↩️" if o["status"] == "refunded" else ""
            items.append(
                t(lang, "history_item",
                  emoji=emoji, name=o["name"] + tag,
                  price=money(o["price"]), content=o["content"])
            )
        body = "\n\n".join(items)
    kb = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(t(lang, "btn_deposit_history"), callback_data="menu:dephistory")],
            [InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:home")],
        ]
    )
    await query.edit_message_text(
        header + body, reply_markup=kb, parse_mode=ParseMode.HTML
    )


_DEP_STATUS = {
    "pending": "⏳",
    "completed": "✅",
    "expired": "⌛",
    "cancelled": "❌",
}


async def show_deposit_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    deposits = db.list_deposits(query.from_user.id)
    header = f"<b>{t(lang, 'dephistory_title')}</b>\n\n"
    if not deposits:
        body = t(lang, "dephistory_empty")
    else:
        lines = []
        for d in deposits:
            icon = _DEP_STATUS.get(d["status"], "•")
            label = t(lang, f"depstatus_{d['status']}") if f"depstatus_{d['status']}" in TEXTS[lang] else d["status"]
            when = datetime.fromtimestamp(d["created_at"]).strftime("%d/%m %H:%M")
            lines.append(f"{icon} {money(d['amount'])} · {label} · {when}")
        body = "\n".join(lines)
    await query.edit_message_text(
        header + body, reply_markup=back_kb(lang, "menu:history"),
        parse_mode=ParseMode.HTML,
    )


async def show_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    lang = user_lang(query.from_user.id)
    text = (
        f"<b>{t(lang, 'lang_title')}</b>\n\n"
        f"{t(lang, 'lang_current', flag=TEXTS[lang]['flag'], name=TEXTS[lang]['lang_name'])}\n\n"
        f"{t(lang, 'lang_choose')}"
    )
    kb = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{TEXTS['id']['flag']} Indonesia", callback_data="lang:id"),
                InlineKeyboardButton(f"{TEXTS['en']['flag']} English", callback_data="lang:en"),
            ],
            [InlineKeyboardButton(t(lang, "btn_back"), callback_data="menu:home")],
        ]
    )
    await query.edit_message_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)


# --------------------------------------------------------------------------- #
# Admin commands
# --------------------------------------------------------------------------- #
async def cmd_addproduct(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin: /addproduct <emoji> <price_idr> <name...>"""
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 3:
        await update.message.reply_text(
            "Usage: /addproduct <emoji> <price_idr> <name>\n"
            "Example: /addproduct 🤖 15000 Kiro Power $200 BH24H"
        )
        return
    emoji = context.args[0]
    try:
        price = int(context.args[1])
    except ValueError:
        await update.message.reply_text("Price must be a whole number (IDR).")
        return
    name = " ".join(context.args[2:])
    pid = db.add_product(emoji, name, price)
    await update.message.reply_text(
        f"✅ Product #{pid} added: {emoji} {name} | {money(price)}\n"
        f"Add stock with: /addstock {pid} <line1> ; <line2> ..."
    )


async def cmd_addstock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin: /addstock <product_id> <line1> ; <line2> ; ..."""
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 2:
        await update.message.reply_text(
            "Usage: /addstock <product_id> <line1> ; <line2> ; ..."
        )
        return
    try:
        pid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Product id must be a number.")
        return
    rest = " ".join(context.args[1:])
    lines = [s.strip() for s in rest.split(";") if s.strip()]
    if not lines:
        await update.message.reply_text("No stock lines provided.")
        return
    n = db.add_stock(pid, lines)
    await update.message.reply_text(f"✅ Added {n} stock item(s) to product #{pid}.")


async def cmd_addbalance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin: /addbalance <user_id> <idr>"""
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) != 2:
        await update.message.reply_text("Usage: /addbalance <user_id> <idr>")
        return
    try:
        target = int(context.args[0])
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text("Invalid arguments.")
        return
    db.add_balance(target, amount)
    await update.message.reply_text(f"✅ Added {money(amount)} to user {target}.")


async def cmd_simulate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin (sandbox): /simulate <order_id> — fake a successful payment."""
    if not is_admin(update.effective_user.id):
        return
    if not config.PAKASIR_SANDBOX:
        await update.message.reply_text("Sandbox mode is disabled.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /simulate <order_id>")
        return
    dep = db.get_deposit_by_order(context.args[0].strip())
    if not dep:
        await update.message.reply_text("Deposit order not found.")
        return
    ok = await pakasir.simulate_payment(dep["order_id"], dep["amount"])
    if ok:
        await credit_deposit(context.application, dep["id"])
        await update.message.reply_text("✅ Simulated payment and credited user.")
    else:
        await update.message.reply_text("⚠️ Simulation failed.")


# --------------------------------------------------------------------------- #
# Bootstrap
# --------------------------------------------------------------------------- #
def seed_demo_products() -> None:
    """Insert a sample catalog (Indonesian names, Rupiah prices) on first run."""
    if db.list_products(active_only=False):
        return
    demo = [
        ("", "Kiro Power $200 Garansi 24 Jam", 30000),
        ("", "Kiro Power $200 Tanpa Garansi", 72000),
        ("", "Cursor Pro | Garansi Full | 1 Bulan", 193000),
        ("", "Verify Phone GPT 5K / Slot | Garansi 30 Hari", 3000),
        ("", "ChatGPT Plus Hotmail Tanpa Garansi", 14000),
        ("", "Kode CDK Tanpa Garansi", 14000),
        ("", "ChatGPT Gmail Garansi 24 Jam", 16000),
        ("", "Gemini Pro 1 Tahun Tanpa Garansi", 15000),
        ("", "Gemini Pro 1 Tahun Garansi Full", 60000),
        ("", "Adobe 1 Bulan Garansi Full", 57000),
        ("", "Spotify Premium 1 Bulan", 12000),
        ("", "Netflix Premium 1 Bulan Sharing", 25000),
        ("", "YouTube Premium 1 Bulan", 18000),
        ("", "Canva Pro 1 Bulan", 10000),
        ("", "Sewa Bot 1 Bulan", 85000),
        ("", "Bot Custom Sesuai Permintaan | 1 Bulan", 330000),
    ]
    for i, (emoji, name, price) in enumerate(demo):
        pid = db.add_product(emoji, name, price, position=i)
        db.add_stock(pid, [f"{name} - DEMO-CODE-{pid:02d}-{n:03d}" for n in range(1, 6)])
    logger.info("Seeded %d demo products.", len(demo))


def main() -> None:
    if not config.BOT_TOKEN:
        raise SystemExit(
            "BOT_TOKEN is not set. Copy .env.example to .env and fill in your token."
        )
    if not config.PAKASIR_SLUG or not config.PAKASIR_API_KEY:
        logger.warning(
            "PAKASIR_SLUG / PAKASIR_API_KEY not set — deposits will fail until configured."
        )
    db.init_db()
    seed_demo_products()

    # Startup banner so the terminal clearly shows the active configuration.
    logger.info("=" * 60)
    logger.info("  %s — starting up", config.BRAND_NAME)
    logger.info("  Admins        : %s", config.ADMIN_IDS or "(none set!)")
    logger.info("  Storefront    : %s", config.STOREFRONT_CATEGORY or "all categories")
    logger.info("  Pakasir       : %s", "configured" if config.PAKASIR_SLUG else "NOT set")
    logger.info("  Sandbox mode  : %s", config.PAKASIR_SANDBOX)
    logger.info("  Web admin     : %s", "on" if config.WEB_ENABLED else "off")
    logger.info("=" * 60)

    app = Application.builder().token(config.BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("addproduct", cmd_addproduct))
    app.add_handler(CommandHandler("addstock", cmd_addstock))
    app.add_handler(CommandHandler("addbalance", cmd_addbalance))
    app.add_handler(CommandHandler("simulate", cmd_simulate))

    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))

    app.add_error_handler(on_error)

    if config.WEB_ENABLED:
        logger.info(
            "Kodein bot + web admin starting (web on http://%s:%s).",
            config.WEB_HOST, config.WEB_PORT,
        )
        asyncio.run(run_bot_and_web(app))
    else:
        logger.info("Kodein bot started (web admin disabled).")
        app.run_polling(allowed_updates=Update.ALL_TYPES)


async def run_bot_and_web(app: Application) -> None:
    """Run the Telegram bot (polling) and the FastAPI admin in one event loop."""
    import uvicorn

    from . import runtime
    from .webadmin import app as web_app

    config_uv = uvicorn.Config(
        web_app,
        host=config.WEB_HOST,
        port=config.WEB_PORT,
        log_level="warning",
    )
    server = uvicorn.Server(config_uv)

    async with app:
        await app.start()
        runtime.bind(app, asyncio.get_running_loop())
        await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
        try:
            await server.serve()  # blocks until shutdown
        finally:
            await app.updater.stop()
            await app.stop()


if __name__ == "__main__":
    main()
