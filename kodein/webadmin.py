"""Web admin panel for the Kodein bot.

Runs in the SAME process as the Telegram bot and shares the same SQLite
database, so any product/stock change made here is instantly visible to the bot.

Login is session-cookie based using credentials from .env
(ADMIN_PANEL_USERNAME / ADMIN_PANEL_PASSWORD).
"""
import secrets

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from . import config
from . import database as db

app = FastAPI(title="Kodein Admin")
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def money(amount) -> str:
    return f"{config.CURRENCY_SYMBOL}{int(round(amount)):,}".replace(",", ".")


def is_authed(request: Request) -> bool:
    return bool(request.session.get("user"))


def esc(s) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · {esc(config.BRAND_NAME)}</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
          background:#0e0f13; color:#e6e6e6; }}
  a {{ color:#8ab4ff; text-decoration:none; }}
  header {{ background:#15171e; padding:16px 24px; display:flex; align-items:center;
            justify-content:space-between; border-bottom:1px solid #23262f; }}
  header h1 {{ font-size:18px; margin:0; }}
  .wrap {{ max-width:1000px; margin:24px auto; padding:0 16px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-bottom:24px; }}
  .card {{ background:#15171e; border:1px solid #23262f; border-radius:12px; padding:16px; }}
  .card .v {{ font-size:24px; font-weight:700; }}
  .card .l {{ color:#9aa0ad; font-size:13px; }}
  table {{ width:100%; border-collapse:collapse; background:#15171e; border-radius:12px; overflow:hidden; }}
  th,td {{ padding:10px 12px; text-align:left; border-bottom:1px solid #23262f; font-size:14px; }}
  th {{ color:#9aa0ad; font-weight:600; }}
  .btn {{ display:inline-block; padding:8px 14px; border-radius:8px; border:1px solid #2c2f3a;
          background:#1d2230; color:#e6e6e6; cursor:pointer; font-size:14px; }}
  .btn:hover {{ background:#262c3d; }}
  .btn-primary {{ background:#3b6cff; border-color:#3b6cff; color:#fff; }}
  .btn-danger {{ background:#e0463a; border-color:#e0463a; color:#fff; }}
  .btn-sm {{ padding:5px 10px; font-size:13px; }}
  .tag-on {{ color:#3ad07a; }}
  .tag-off {{ color:#e0463a; }}
  form.inline {{ display:inline; }}
  input,textarea {{ width:100%; padding:10px; background:#0e0f13; border:1px solid #2c2f3a;
                    border-radius:8px; color:#e6e6e6; font-size:14px; margin-top:4px; }}
  label {{ display:block; margin-bottom:12px; font-size:13px; color:#9aa0ad; }}
  .row {{ display:grid; grid-template-columns:repeat(2,1fr); gap:12px; }}
  .login-box {{ max-width:360px; margin:80px auto; background:#15171e; border:1px solid #23262f;
                border-radius:14px; padding:28px; }}
  .err {{ background:#3a1d1d; border:1px solid #e0463a; color:#ffb4ad; padding:10px;
          border-radius:8px; margin-bottom:14px; font-size:14px; }}
  .actions {{ display:flex; gap:6px; flex-wrap:wrap; }}
  nav a {{ margin-left:16px; }}
</style>
</head>
<body>
{body}
</body>
</html>"""


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
@app.get("/login", response_class=HTMLResponse)
async def login_form(request: Request, error: str = ""):
    if is_authed(request):
        return RedirectResponse("/", status_code=302)
    err = f'<div class="err">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="login-box">
      <h1>🔐 {esc(config.BRAND_NAME)} Admin</h1>
      {err}
      <form method="post" action="/login">
        <label>Username
          <input name="username" autofocus required>
        </label>
        <label>Password
          <input name="password" type="password" required>
        </label>
        <button class="btn btn-primary" type="submit" style="width:100%">Masuk</button>
      </form>
    </div>"""
    return page("Login", body)


@app.post("/login")
async def login_submit(
    request: Request, username: str = Form(...), password: str = Form(...)
):
    ok_user = secrets.compare_digest(username, config.ADMIN_PANEL_USERNAME)
    ok_pass = secrets.compare_digest(password, config.ADMIN_PANEL_PASSWORD)
    if ok_user and ok_pass:
        request.session["user"] = username
        return RedirectResponse("/", status_code=302)
    return RedirectResponse("/login?error=Username atau password salah", status_code=302)


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


def _guard(request: Request):
    if not is_authed(request):
        return RedirectResponse("/login", status_code=302)
    return None


def _actor(request: Request) -> str:
    return request.session.get("user", "admin")


def _audit(request: Request, action: str, detail: str = "") -> None:
    db.add_audit(_actor(request), action, detail)


def _header(active: str = "") -> str:
    return f"""
    <header>
      <h1>👑 {esc(config.BRAND_NAME)} <span style="color:#9aa0ad;font-weight:400">Admin</span></h1>
      <nav>
        <a href="/">Dashboard</a>
        <a href="/products">Produk</a>
        <a href="/categories">Kategori</a>
        <a href="/orders">Pesanan</a>
        <a href="/users">Pengguna</a>
        <a href="/broadcast">Broadcast</a>
        <a href="/report">Laporan</a>
        <a href="/audit">Log</a>
        <a href="/logout">Keluar</a>
      </nav>
    </header>"""


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    if (r := _guard(request)):
        return r
    products = db.list_products(active_only=False)
    rows = ""
    for o in db.recent_orders(15):
        rows += (
            f"<tr><td>#{o['id']}</td><td>{esc(o['name'])}</td>"
            f"<td>{money(o['price'])}</td><td>{esc(o['user_id'])}</td></tr>"
        )
    if not rows:
        rows = '<tr><td colspan="4" style="color:#9aa0ad">Belum ada pesanan.</td></tr>'

    body = _header("dashboard") + f"""
    <div class="wrap">
      <div class="cards">
        <div class="card"><div class="v">{len(products)}</div><div class="l">Produk</div></div>
        <div class="card"><div class="v">{db.count_users()}</div><div class="l">Pengguna</div></div>
        <div class="card"><div class="v">{db.count_orders()}</div><div class="l">Pesanan</div></div>
        <div class="card"><div class="v">{money(db.total_revenue())}</div><div class="l">Pendapatan</div></div>
      </div>
      <h2>Pesanan Terbaru</h2>
      <table>
        <tr><th>ID</th><th>Produk</th><th>Harga</th><th>User ID</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Dashboard", body)


# --------------------------------------------------------------------------- #
# Products list
# --------------------------------------------------------------------------- #
@app.get("/products", response_class=HTMLResponse)
async def products(request: Request):
    if (r := _guard(request)):
        return r
    rows = ""
    for p in db.list_products(active_only=False):
        active = (
            '<span class="tag-on">● Aktif</span>'
            if p["active"] else '<span class="tag-off">● Nonaktif</span>'
        )
        toggle_label = "Nonaktifkan" if p["active"] else "Aktifkan"
        cat = db.get_category(p["category_id"]) if p["category_id"] else None
        cat_label = esc(cat["name"]) if cat else '<span style="color:#9aa0ad">-</span>'
        price_label = money(p["price"])
        stock = db.product_stock_count(p["id"])
        sold = db.product_sold_count(p["id"])
        stock_label = f"{stock} <span style=\"color:#9aa0ad\">/ terjual {sold}</span>"
        stock_btn = f'<a class="btn btn-sm" href="/products/{p["id"]}/stock">Stok</a>'
        edit_link = f"/products/{p['id']}/edit"
        rows += f"""
        <tr>
          <td>#{p['id']}</td>
          <td>{(esc(p['emoji']) + ' ') if p['emoji'] else ''}{esc(p['name'])}</td>
          <td>{cat_label}</td>
          <td>{price_label}</td>
          <td>{stock_label}</td>
          <td>{active}</td>
          <td><div class="actions">
            <a class="btn btn-sm" href="{edit_link}">Edit</a>
            {stock_btn}
            <form class="inline" method="post" action="/products/{p['id']}/toggle">
              <button class="btn btn-sm" type="submit">{toggle_label}</button>
            </form>
            <form class="inline" method="post" action="/products/{p['id']}/delete"
                  onsubmit="return confirm('Hapus produk ini beserta stoknya?')">
              <button class="btn btn-sm btn-danger" type="submit">Hapus</button>
            </form>
          </div></td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="7" style="color:#9aa0ad">Belum ada produk.</td></tr>'

    body = _header("products") + f"""
    <div class="wrap">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
        <h2 style="margin:0">Produk</h2>
        <a class="btn btn-primary" href="/products/new">+ Tambah Produk</a>
      </div>
      <table>
        <tr><th>ID</th><th>Nama</th><th>Kategori</th><th>Harga</th><th>Stok</th><th>Status</th><th>Aksi</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Produk", body)


# --------------------------------------------------------------------------- #
# Product create / edit
# --------------------------------------------------------------------------- #
def _category_options(selected=None) -> str:
    opts = ['<option value="">- Tanpa kategori -</option>']
    for c in db.list_categories():
        sel = " selected" if selected is not None and c["id"] == selected else ""
        label = f"{(c['emoji'] + ' ') if c['emoji'] else ''}{c['name']}"
        opts.append(f'<option value="{c["id"]}"{sel}>{esc(label)}</option>')
    return "".join(opts)


def _product_form(action: str, p=None) -> str:
    emoji = esc(p["emoji"]) if p else ""
    name = esc(p["name"]) if p else ""
    price = int(p["price"]) if p else 0
    cat_id = p["category_id"] if p else None
    return f"""
    <div class="wrap">
      <h2>{'Edit' if p else 'Tambah'} Produk</h2>
      <form method="post" action="{action}">
        <div class="row">
          <label>Emoji (opsional)
            <input name="emoji" value="{emoji}" maxlength="8" placeholder="kosongkan jika tidak perlu">
          </label>
          <label>Harga (Rp)
            <input name="price" type="number" min="0" value="{price}" required>
          </label>
        </div>
        <label>Nama Produk
          <input name="name" value="{name}" required>
        </label>
        <label>Kategori
          <select name="category_id">{_category_options(cat_id)}</select>
        </label>
        <button class="btn btn-primary" type="submit">Simpan</button>
        <a class="btn" href="/products">Batal</a>
      </form>
    </div>"""


@app.get("/products/new", response_class=HTMLResponse)
async def product_new(request: Request):
    if (r := _guard(request)):
        return r
    return page("Tambah Produk", _header() + _product_form("/products/new"))


@app.post("/products/new")
async def product_new_submit(
    request: Request,
    emoji: str = Form(""),
    name: str = Form(...),
    price: int = Form(...),
    category_id: str = Form(""),
):
    if (r := _guard(request)):
        return r
    pid = db.add_product(emoji.strip(), name.strip(), price, db.next_position())
    cid = int(category_id) if category_id.strip().isdigit() else None
    db.set_product_category(pid, cid)
    _audit(request, "add_product", f"#{pid} {name} {price}")
    return RedirectResponse("/products", status_code=302)


@app.get("/products/{pid}/edit", response_class=HTMLResponse)
async def product_edit(request: Request, pid: int):
    if (r := _guard(request)):
        return r
    p = db.get_product(pid)
    if not p:
        return RedirectResponse("/products", status_code=302)
    return page("Edit Produk", _header() + _product_form(f"/products/{pid}/edit", p))


@app.post("/products/{pid}/edit")
async def product_edit_submit(
    request: Request,
    pid: int,
    emoji: str = Form(""),
    name: str = Form(...),
    price: int = Form(...),
    category_id: str = Form(""),
):
    if (r := _guard(request)):
        return r
    db.update_product(pid, emoji=emoji.strip(), name=name.strip(), price=price)
    cid = int(category_id) if category_id.strip().isdigit() else None
    db.set_product_category(pid, cid)
    _audit(request, "edit_product", f"#{pid} {name} {price}")
    return RedirectResponse("/products", status_code=302)


# --------------------------------------------------------------------------- #
# Product toggle / delete
# --------------------------------------------------------------------------- #
@app.post("/products/{pid}/toggle")
async def product_toggle(request: Request, pid: int):
    if (r := _guard(request)):
        return r
    p = db.get_product(pid)
    if p:
        db.set_product_active(pid, 0 if p["active"] else 1)
        _audit(request, "toggle_product", f"#{pid} active={0 if p['active'] else 1}")
    return RedirectResponse("/products", status_code=302)


@app.post("/products/{pid}/delete")
async def product_delete(request: Request, pid: int):
    if (r := _guard(request)):
        return r
    db.delete_product(pid)
    _audit(request, "delete_product", f"#{pid}")
    return RedirectResponse("/products", status_code=302)


# --------------------------------------------------------------------------- #
# Stock management
# --------------------------------------------------------------------------- #
@app.get("/products/{pid}/stock", response_class=HTMLResponse)
async def product_stock(request: Request, pid: int):
    if (r := _guard(request)):
        return r
    p = db.get_product(pid)
    if not p:
        return RedirectResponse("/products", status_code=302)
    rows = ""
    for s in db.list_stock(pid):
        if s["sold"]:
            status = '<span class="tag-off">terjual</span>'
            action = ""
        elif s["reserved"]:
            status = '<span style="color:#e0a93a">dipesan</span>'
            action = ""
        else:
            status = '<span class="tag-on">tersedia</span>'
            action = f"""<form class="inline" method="post"
                action="/products/{pid}/stock/{s['id']}/delete">
                <button class="btn btn-sm btn-danger" type="submit">Hapus</button></form>"""
        rows += (
            f"<tr><td>#{s['id']}</td><td><code>{esc(s['content'])}</code></td>"
            f"<td>{status}</td><td>{action}</td></tr>"
        )
    if not rows:
        rows = '<tr><td colspan="4" style="color:#9aa0ad">Belum ada stok.</td></tr>'

    body = _header() + f"""
    <div class="wrap">
      <h2>Stok · {esc(p['emoji'])} {esc(p['name'])}</h2>
      <p style="color:#9aa0ad">Tersedia: {db.product_stock_count(pid)} · Terjual: {db.product_sold_count(pid)}</p>
      <form method="post" action="/products/{pid}/stock">
        <label>Tambah stok (satu item per baris)
          <textarea name="lines" rows="5" placeholder="akun1:pass1&#10;akun2:pass2"></textarea>
        </label>
        <button class="btn btn-primary" type="submit">Tambah Stok</button>
        <a class="btn" href="/products">Kembali</a>
      </form>
      <h3 style="margin-top:24px">Daftar Stok</h3>
      <table>
        <tr><th>ID</th><th>Konten</th><th>Status</th><th>Aksi</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Stok", body)


@app.post("/products/{pid}/stock")
async def product_stock_add(request: Request, pid: int, lines: str = Form("")):
    if (r := _guard(request)):
        return r
    items = [ln.strip() for ln in lines.splitlines() if ln.strip()]
    if items:
        db.add_stock(pid, items)
        db.reset_low_stock_flag_if_restocked(pid, config.LOW_STOCK_THRESHOLD)
        _audit(request, "add_stock", f"#{pid} +{len(items)}")
    return RedirectResponse(f"/products/{pid}/stock", status_code=302)


@app.post("/products/{pid}/stock/{sid}/delete")
async def product_stock_delete(request: Request, pid: int, sid: int):
    if (r := _guard(request)):
        return r
    db.delete_stock_item(sid)
    _audit(request, "delete_stock", f"product #{pid} stock #{sid}")
    return RedirectResponse(f"/products/{pid}/stock", status_code=302)


# --------------------------------------------------------------------------- #
# Orders + refund
# --------------------------------------------------------------------------- #
@app.get("/orders", response_class=HTMLResponse)
async def orders_page(request: Request):
    if (r := _guard(request)):
        return r
    rows = ""
    for o in db.recent_orders(100):
        refunded = o["status"] == "refunded"
        status = (
            '<span class="tag-off">refunded</span>' if refunded
            else '<span class="tag-on">aktif</span>'
        )
        action = "" if refunded else f"""
            <form class="inline" method="post" action="/orders/{o['id']}/refund"
                  onsubmit="return confirm('Refund order ini? Saldo dikembalikan dan stok dikembalikan.')">
              <button class="btn btn-sm btn-danger" type="submit">Refund</button>
            </form>"""
        rows += (
            f"<tr><td>#{o['id']}</td><td>{esc(o['name'])}</td>"
            f"<td>{money(o['price'])}</td><td>{esc(o['user_id'])}</td>"
            f"<td>{status}</td><td>{action}</td></tr>"
        )
    if not rows:
        rows = '<tr><td colspan="6" style="color:#9aa0ad">Belum ada pesanan.</td></tr>'
    body = _header("orders") + f"""
    <div class="wrap">
      <h2>Pesanan</h2>
      <table>
        <tr><th>ID</th><th>Produk</th><th>Harga</th><th>User</th><th>Status</th><th>Aksi</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Pesanan", body)


@app.post("/orders/{oid}/refund")
async def order_refund(request: Request, oid: int):
    if (r := _guard(request)):
        return r
    result = db.refund_order(oid, restock=True)
    if result:
        _audit(request, "refund_order", f"#{oid} {result['name']} {result['price']}")
        # restocking may push stock back above threshold -> allow new alerts
        db.reset_low_stock_flag_if_restocked(result["product_id"], config.LOW_STOCK_THRESHOLD)
        try:
            from . import runtime
            runtime.send_message_threadsafe(
                result["user_id"],
                f"↩️ Pesanan kamu telah di-refund.\n"
                f"🛍 {result['name']}\n"
                f"💰 {money(result['price'])} dikembalikan ke saldo kamu.",
            )
        except Exception:
            pass
    return RedirectResponse("/orders", status_code=302)


# --------------------------------------------------------------------------- #
# Users
# --------------------------------------------------------------------------- #
@app.get("/users", response_class=HTMLResponse)
async def users_page(request: Request, q: str = ""):
    if (r := _guard(request)):
        return r
    rows = ""
    for u in db.list_users(limit=200, search=q.strip()):
        banned = u["banned"]
        status = (
            '<span class="tag-off">diblokir</span>' if banned
            else '<span class="tag-on">aktif</span>'
        )
        ban_label = "Unban" if banned else "Ban"
        uname = f"@{u['username']}" if u["username"] else "-"
        rows += f"""
        <tr>
          <td>{esc(u['user_id'])}</td>
          <td>{esc(u['first_name'] or '')} {esc(uname)}</td>
          <td>{money(u['balance'])}</td>
          <td>{money(u['total_spent'])}</td>
          <td>{u['total_orders']}</td>
          <td>{status}</td>
          <td><div class="actions">
            <form class="inline" method="post" action="/users/{u['user_id']}/balance">
              <input name="amount" type="number" step="any" placeholder="±Rp" style="width:90px">
              <button class="btn btn-sm" type="submit">Saldo</button>
            </form>
            <form class="inline" method="post" action="/users/{u['user_id']}/ban">
              <button class="btn btn-sm btn-danger" type="submit">{ban_label}</button>
            </form>
          </div></td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="7" style="color:#9aa0ad">Tidak ada pengguna.</td></tr>'
    body = _header("users") + f"""
    <div class="wrap">
      <h2>Pengguna</h2>
      <form method="get" action="/users" style="margin-bottom:14px">
        <input name="q" value="{esc(q)}" placeholder="Cari nama / username / id"
               style="max-width:320px;display:inline-block">
        <button class="btn" type="submit">Cari</button>
      </form>
      <table>
        <tr><th>ID</th><th>Nama</th><th>Saldo</th><th>Belanja</th><th>Order</th><th>Status</th><th>Aksi</th></tr>
        {rows}
      </table>
      <p style="color:#9aa0ad;font-size:13px;margin-top:12px">
        Kolom Saldo: isi nominal untuk menambah, atau angka negatif untuk mengurangi.
      </p>
    </div>"""
    return page("Pengguna", body)


@app.post("/users/{uid}/balance")
async def user_balance(request: Request, uid: int, amount: str = Form("")):
    if (r := _guard(request)):
        return r
    try:
        delta = float(amount)
    except ValueError:
        return RedirectResponse("/users", status_code=302)
    db.add_balance(uid, delta)
    _audit(request, "adjust_balance", f"user {uid} {delta:+}")
    try:
        from . import runtime
        verb = "ditambahkan ke" if delta >= 0 else "dikurangi dari"
        runtime.send_message_threadsafe(
            uid, f"💰 {money(abs(delta))} {verb} saldo kamu oleh admin."
        )
    except Exception:
        pass
    return RedirectResponse("/users", status_code=302)


@app.post("/users/{uid}/ban")
async def user_ban(request: Request, uid: int):
    if (r := _guard(request)):
        return r
    u = db.get_user(uid)
    if u:
        new_state = 0 if u["banned"] else 1
        db.set_banned(uid, new_state)
        _audit(request, "ban_user" if new_state else "unban_user", f"user {uid}")
    return RedirectResponse("/users", status_code=302)


# --------------------------------------------------------------------------- #
# Broadcast
# --------------------------------------------------------------------------- #
@app.get("/broadcast", response_class=HTMLResponse)
async def broadcast_page(request: Request, sent: str = ""):
    if (r := _guard(request)):
        return r
    note = f'<div class="card" style="margin-bottom:14px">{esc(sent)}</div>' if sent else ""
    body = _header("broadcast") + f"""
    <div class="wrap">
      <h2>Broadcast / Pengumuman</h2>
      {note}
      <form method="post" action="/broadcast">
        <label>Pesan (mendukung HTML dasar: &lt;b&gt;, &lt;i&gt;, &lt;code&gt;)
          <textarea name="message" rows="6" required
            placeholder="Halo! Ada promo spesial hari ini..."></textarea>
        </label>
        <button class="btn btn-primary" type="submit"
          onclick="return confirm('Kirim pesan ke semua pengguna?')">Kirim ke Semua</button>
      </form>
      <p style="color:#9aa0ad;font-size:13px;margin-top:12px">
        Total pengguna: {db.count_users()}
      </p>
    </div>"""
    return page("Broadcast", body)


@app.post("/broadcast")
async def broadcast_submit(request: Request, message: str = Form(...)):
    if (r := _guard(request)):
        return r
    msg = message.strip()
    if not msg:
        return RedirectResponse("/broadcast", status_code=302)
    from . import runtime
    user_ids = db.all_user_ids()
    # This endpoint runs on the SAME event loop as the bot, so await the
    # broadcast coroutine directly. (Using run_coroutine_threadsafe + .result()
    # here would block the loop and deadlock.)
    try:
        result = await runtime.broadcast(user_ids, msg, parse_mode="HTML")
    except Exception as exc:  # noqa: BLE001
        result = {"sent": 0, "failed": len(user_ids)}
        summary = f"⚠️ Broadcast gagal: {esc(str(exc))}"
        _audit(request, "broadcast", f"error: {exc}")
        return RedirectResponse(f"/broadcast?sent={summary}", status_code=302)
    _audit(request, "broadcast", f"sent={result['sent']} failed={result['failed']}")
    summary = f"✅ Terkirim: {result['sent']} · Gagal: {result['failed']}"
    return RedirectResponse(f"/broadcast?sent={summary}", status_code=302)


# --------------------------------------------------------------------------- #
# Sales report + CSV export
# --------------------------------------------------------------------------- #
@app.get("/report", response_class=HTMLResponse)
async def report_page(request: Request):
    if (r := _guard(request)):
        return r
    day_rows = ""
    for d in db.sales_by_day(14):
        day_rows += (
            f"<tr><td>{esc(d['d'])}</td><td>{d['n']}</td><td>{money(d['rev'])}</td></tr>"
        )
    if not day_rows:
        day_rows = '<tr><td colspan="3" style="color:#9aa0ad">Belum ada data.</td></tr>'

    prod_rows = ""
    for p in db.sales_by_product():
        prod_rows += (
            f"<tr><td>{esc(p['name'])}</td><td>{p['n']}</td><td>{money(p['rev'])}</td></tr>"
        )
    if not prod_rows:
        prod_rows = '<tr><td colspan="3" style="color:#9aa0ad">Belum ada data.</td></tr>'

    body = _header("report") + f"""
    <div class="wrap">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <h2 style="margin:0">Laporan Penjualan</h2>
        <a class="btn" href="/report/export.csv">⬇️ Ekspor CSV</a>
      </div>
      <h3 style="margin-top:20px">Per Hari (14 hari terakhir)</h3>
      <table>
        <tr><th>Tanggal</th><th>Pesanan</th><th>Pendapatan</th></tr>
        {day_rows}
      </table>
      <h3 style="margin-top:24px">Per Produk</h3>
      <table>
        <tr><th>Produk</th><th>Terjual</th><th>Pendapatan</th></tr>
        {prod_rows}
      </table>
    </div>"""
    return page("Laporan", body)


@app.get("/report/export.csv")
async def report_export(request: Request):
    if (r := _guard(request)):
        return r
    import csv
    import io as _io
    from datetime import datetime

    buf = _io.StringIO()
    w = csv.writer(buf)
    w.writerow(["order_id", "user_id", "product", "price", "status", "datetime"])
    for o in db.all_orders_for_export():
        w.writerow([
            o["id"], o["user_id"], o["name"], int(o["price"]), o["status"],
            datetime.fromtimestamp(o["created_at"]).strftime("%Y-%m-%d %H:%M:%S"),
        ])
    from fastapi.responses import Response
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=kodein_orders.csv"},
    )


# --------------------------------------------------------------------------- #
# Audit log
# --------------------------------------------------------------------------- #
@app.get("/audit", response_class=HTMLResponse)
async def audit_page(request: Request):
    if (r := _guard(request)):
        return r
    from datetime import datetime
    rows = ""
    for a in db.list_audit(200):
        when = datetime.fromtimestamp(a["created_at"]).strftime("%Y-%m-%d %H:%M:%S")
        rows += (
            f"<tr><td>{esc(when)}</td><td>{esc(a['actor'])}</td>"
            f"<td>{esc(a['action'])}</td><td>{esc(a['detail'])}</td></tr>"
        )
    if not rows:
        rows = '<tr><td colspan="4" style="color:#9aa0ad">Belum ada aktivitas.</td></tr>'
    body = _header("audit") + f"""
    <div class="wrap">
      <h2>Audit Log</h2>
      <table>
        <tr><th>Waktu</th><th>Admin</th><th>Aksi</th><th>Detail</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Audit Log", body)


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
@app.get("/categories", response_class=HTMLResponse)
async def categories_page(request: Request):
    if (r := _guard(request)):
        return r
    rows = ""
    for c in db.list_categories():
        n = db.count_products_in_category(c["id"], active_only=False)
        rows += f"""
        <tr>
          <td>#{c['id']}</td>
          <td>{(esc(c['emoji']) + ' ') if c['emoji'] else ''}{esc(c['name'])}</td>
          <td>{c['position']}</td>
          <td>{n} produk</td>
          <td><div class="actions">
            <form class="inline" method="post" action="/categories/{c['id']}/delete"
                  onsubmit="return confirm('Hapus kategori ini? Produk di dalamnya jadi tanpa kategori.')">
              <button class="btn btn-sm btn-danger" type="submit">Hapus</button>
            </form>
          </div></td>
        </tr>"""
    if not rows:
        rows = '<tr><td colspan="5" style="color:#9aa0ad">Belum ada kategori.</td></tr>'

    current = esc(config.STOREFRONT_CATEGORY) if config.STOREFRONT_CATEGORY else "(semua kategori)"
    body = _header("categories") + f"""
    <div class="wrap">
      <h2>Kategori</h2>
      <p style="color:#9aa0ad;font-size:13px">
        Etalase pelanggan saat ini menampilkan: <b>{current}</b>
        (atur lewat <code>STOREFRONT_CATEGORY</code> di .env).
      </p>
      <form method="post" action="/categories/new" style="margin:14px 0">
        <div class="row">
          <label>Nama Kategori
            <input name="name" required placeholder="Aplikasi Premium">
          </label>
          <label>Emoji (opsional)
            <input name="emoji" maxlength="8" placeholder="opsional">
          </label>
        </div>
        <button class="btn btn-primary" type="submit">+ Tambah Kategori</button>
      </form>
      <table>
        <tr><th>ID</th><th>Nama</th><th>Urutan</th><th>Isi</th><th>Aksi</th></tr>
        {rows}
      </table>
    </div>"""
    return page("Kategori", body)


@app.post("/categories/new")
async def category_new(request: Request, name: str = Form(...), emoji: str = Form("")):
    if (r := _guard(request)):
        return r
    if name.strip():
        cid = db.add_category(name.strip(), emoji.strip(), db.next_category_position())
        _audit(request, "add_category", f"#{cid} {name}")
    return RedirectResponse("/categories", status_code=302)


@app.post("/categories/{cid}/delete")
async def category_delete(request: Request, cid: int):
    if (r := _guard(request)):
        return r
    db.delete_category(cid)
    _audit(request, "delete_category", f"#{cid}")
    return RedirectResponse("/categories", status_code=302)
