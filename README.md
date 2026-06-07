# KODEIN — Telegram Auto-Order Bot (Rupiah / Pakasir QRIS)

A digital-asset store bot for Telegram, inspired by the reference UI. Users browse
products, top up their balance via **Pakasir QRIS** (Rupiah), and get items
delivered instantly. Ships with a **web admin panel** that runs in the same
process and shares the same database, so one deploy covers both.

## Features

- 🛒 **Products** — catalog with live stock indicator (✅/❌)
- 💳 **Two ways to buy** — pay with deposit balance, or pay now via QRIS
- 💵 **Deposit** — Pakasir QRIS: generates a QR code, auto-confirms payment by
  polling the Pakasir Transaction Detail API
- 🧾 **History** — per-user order history with delivered content
- 💬 **Support / 🔔 Notifications** menus
- 🌐 **Language** — Indonesia �� and English ��
- 👑 **Main menu** showing balance, total spent and total orders (all in Rupiah)
- 🖥 **Web admin panel** — dashboard, products, stock, orders, users, broadcast, reports, audit log
- 📢 **Channel notifications** — auto-posts every successful purchase to a Telegram channel
- ⚠️ **Low-stock alerts** — DMs admins when a product hits the low-stock threshold
- 💵 **Deposit history** — users can review their top-ups and statuses in the bot
- ↩️ **Refunds** — admin refunds an order, returning balance and restocking the item
- 👥 **User management** — adjust balance, ban/unban from the panel
- 📣 **Broadcast** — send an announcement to all users from the panel
- 📊 **Sales reports** — per-day and per-product, with CSV export
- 🛡 **Anti-spam** — per-user rate limiting on bot actions
- 🧾 **Audit log** — records admin actions (product, stock, refund, ban, broadcast)
- 🧹 **Auto-cleanup** — QR images are deleted when a payment is cancelled or expires
- 🛠 **Admin commands** to manage products, stock and balances from Telegram

## Project structure

```
Kodein-TBOT/
├── run.py              # entry point:  python run.py
├── kodein/             # application package
│   ├── __init__.py
│   ├── bot.py          # Telegram handlers + combined bot/web runner
│   ├── webadmin.py     # FastAPI admin panel
│   ├── pakasir.py      # Pakasir payment client
│   ├── database.py     # SQLite data layer
│   ├── locales.py      # ID/EN strings
│   ├── config.py       # settings from .env
│   └── runtime.py      # bridge so the panel can message users via the bot
├── data/               # SQLite database (gitignored)
├── .env / .env.example / requirements.txt / README.md
```

## Setup

1. Install Python 3.10+.
2. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Create your config:
   ```powershell
   copy .env.example .env
   ```
   Then edit `.env`:
   - `BOT_TOKEN` — from [@BotFather](https://t.me/BotFather)
   - `ADMIN_IDS` — your numeric Telegram user id (from [@userinfobot](https://t.me/userinfobot))
   - `PAKASIR_SLUG` and `PAKASIR_API_KEY` — from your Pakasir project detail page
   - `PAKASIR_METHOD` — `qris` (default), or a VA method like `bri_va`, `bni_va`, `permata_va`
   - `MIN_DEPOSIT` — minimum top-up in IDR
   - `PAKASIR_SANDBOX` — set `true` while your Pakasir project is in Sandbox mode
   - `ADMIN_PANEL_USERNAME` / `ADMIN_PANEL_PASSWORD` — web admin login
   - `WEB_PORT` — port for the web admin panel (default 8080)
   - `SECRET_KEY` — long random string used to sign admin session cookies
4. Run:
   ```powershell
   python run.py
   ```

On first run the bot seeds a demo catalog with placeholder stock so you can test
immediately. Prices are in Rupiah. The Telegram bot and the web admin panel run
together in the same process — one command, one deploy.

## Web admin panel

Open `http://<server>:8080` (or your `WEB_PORT`) and log in with
`ADMIN_PANEL_USERNAME` / `ADMIN_PANEL_PASSWORD`. The panel has:

- **Dashboard** — products, users, orders, revenue, recent orders
- **Produk** — add / edit / delete products, activate/deactivate, manage stock
- **Pesanan** — list orders and **refund** (returns balance + restocks the item)
- **Pengguna** — search users, adjust balance (±), ban/unban
- **Broadcast** — send an announcement to all users
- **Laporan** — sales per day and per product, with **CSV export**
- **Log** — audit trail of admin actions

Because the panel and the bot share the same SQLite database (and the same
process), changes are reflected immediately and the panel can message users
through the live bot (refund notices, balance changes, broadcasts). To run the
bot without the web panel, set `WEB_ENABLED=false`.

## Operational settings

- `LOW_STOCK_THRESHOLD` — when a product's available stock drops to/below this,
  all admins get a one-time DM alert (resets after you restock).
- `RATE_LIMIT_SECONDS` — minimum seconds between bot actions per user (anti-spam).
- Cancelled or expired QRIS payments automatically delete their QR image message.

## Channel notifications

Set `NOTIFY_CHANNEL` in `.env` to a channel id (e.g. `-1001234567890`) or
`@channelusername`, and add the bot as an **admin** of that channel. After every
successful purchase (both balance and QRIS), the bot posts a notification there:

```
🎉 Pembelian Baru!
🛍 Produk: 🎵 Spotify Premium 1 Bulan
💵 Harga: Rp12.000
💳 Metode: 📲 QRIS
👤 Pembeli: Seorang pelanggan
🏬 KODEIN STORE
```

Set `NOTIFY_HIDE_BUYER=false` to show the buyer's name/username instead of the
generic "Seorang pelanggan". When `NOTIFY_CHANNEL` uses an `@username`, the bot's
in-app **Notifikasi** menu also shows an "Open channel" button.

## How the deposit works (Pakasir)

1. User taps **Deposit** and enters an amount in Rupiah.
2. The bot calls `POST /api/transactioncreate/{method}` and receives a QR string,
   total payment and expiry.
3. The QR string is rendered to an image and sent to the user.
4. A background task polls `GET /api/transactiondetail` every
   `POLL_INTERVAL_SECONDS`. When status is `completed`, the user's balance is
   credited automatically. The **I have paid / Check** button also forces a check.

### Optional: real-time webhook

Pakasir can POST a webhook when payment completes. To use it instead of (or
alongside) polling, set your project's Webhook URL and add a small web endpoint
that looks up the deposit by `order_id`, verifies `amount`, then calls
`credit_deposit(application, deposit_id)`. Polling already covers confirmation,
so the webhook is optional.

### Sandbox testing

With `PAKASIR_SANDBOX=true`, an admin can fake a payment:
```
/simulate <order_id>
```

## Admin commands

| Command | Description |
|---------|-------------|
| `/addproduct <emoji> <price_idr> <name>` | Add a product. Example: `/addproduct 🤖 15000 Kiro Power $200 BH24H` |
| `/addstock <product_id> <line1> ; <line2> ; ...` | Add deliverable stock lines |
| `/addbalance <user_id> <idr>` | Manually credit a user |
| `/simulate <order_id>` | Sandbox only: simulate a successful payment |

## File overview

| File | Purpose |
|------|---------|
| `bot.py` | Handlers, keyboards, deposit flow, combined bot+web runner |
| `webadmin.py` | FastAPI web admin panel (products, stock, dashboard) |
| `pakasir.py` | Pakasir API client (create / detail / cancel / simulate) |
| `database.py` | SQLite data layer (users, products, stock, orders, deposits) |
| `locales.py` | ID/EN translation strings |
| `config.py` | Loads settings from `.env` |

> ⚠️ Security: never commit your real `.env`. The bot stores data in `kodein.db`
> (gitignored). Treat `PAKASIR_API_KEY`, `ADMIN_PANEL_PASSWORD` and `SECRET_KEY`
> as secrets. In production put the web panel behind HTTPS (e.g. a reverse proxy).
