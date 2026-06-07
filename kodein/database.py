"""SQLite data layer for the Kodein bot.

Tables:
  users     - telegram users, balance, totals, language
  products  - catalog items with stock (delivered as text lines)
  orders    - completed purchases
  deposits  - pending/finished top-up requests
"""
import sqlite3
import time
from contextlib import contextmanager

from .config import DB_PATH


@contextmanager
def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id      INTEGER PRIMARY KEY,
                username     TEXT,
                first_name   TEXT,
                balance      REAL    NOT NULL DEFAULT 0,
                total_spent  REAL    NOT NULL DEFAULT 0,
                total_orders INTEGER NOT NULL DEFAULT 0,
                language     TEXT    NOT NULL DEFAULT 'id',
                banned       INTEGER NOT NULL DEFAULT 0,
                created_at   INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS categories (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                name      TEXT    NOT NULL,
                emoji     TEXT    NOT NULL DEFAULT '',
                position  INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS products (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                emoji     TEXT    NOT NULL DEFAULT '',
                name      TEXT    NOT NULL,
                price     REAL    NOT NULL,
                active    INTEGER NOT NULL DEFAULT 1,
                position  INTEGER NOT NULL DEFAULT 0,
                low_stock_alerted INTEGER NOT NULL DEFAULT 0,
                category_id INTEGER,
                ptype     TEXT    NOT NULL DEFAULT 'stock',
                description TEXT   NOT NULL DEFAULT '',
                smm_service_id INTEGER,
                smm_min   INTEGER NOT NULL DEFAULT 0,
                smm_max   INTEGER NOT NULL DEFAULT 0,
                smm_refill INTEGER NOT NULL DEFAULT 0,
                price_per_1000 REAL NOT NULL DEFAULT 0,
                smm_type  TEXT    NOT NULL DEFAULT 'default'
            );

            CREATE TABLE IF NOT EXISTS stock (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                content    TEXT    NOT NULL,
                sold       INTEGER NOT NULL DEFAULT 0,
                reserved   INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                name       TEXT    NOT NULL,
                price      REAL    NOT NULL,
                content    TEXT    NOT NULL,
                status     TEXT    NOT NULL DEFAULT 'active',
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS deposits (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                order_id       TEXT    NOT NULL UNIQUE,
                amount         INTEGER NOT NULL,
                total_payment  INTEGER NOT NULL DEFAULT 0,
                payment_method TEXT    NOT NULL DEFAULT 'qris',
                payment_number TEXT,
                status         TEXT    NOT NULL DEFAULT 'pending',
                created_at     INTEGER NOT NULL,
                expires_at     INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS product_payments (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                order_id       TEXT    NOT NULL UNIQUE,
                product_id     INTEGER NOT NULL,
                stock_id       INTEGER NOT NULL,
                amount         INTEGER NOT NULL,
                total_payment  INTEGER NOT NULL DEFAULT 0,
                payment_method TEXT    NOT NULL DEFAULT 'qris',
                payment_number TEXT,
                status         TEXT    NOT NULL DEFAULT 'pending',
                created_at     INTEGER NOT NULL,
                expires_at     INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                actor      TEXT    NOT NULL,
                action     TEXT    NOT NULL,
                detail     TEXT    NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS smm_orders (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id        INTEGER NOT NULL,
                product_id     INTEGER NOT NULL,
                name           TEXT    NOT NULL,
                target         TEXT    NOT NULL,
                quantity       INTEGER NOT NULL,
                price          REAL    NOT NULL,
                provider_order TEXT,
                status         TEXT    NOT NULL DEFAULT 'pending',
                refill_id      TEXT,
                created_at     INTEGER NOT NULL
            );
            """
        )
        _migrate(c)


def _migrate(c) -> None:
    """Add columns introduced after the initial schema (for existing DBs)."""
    def cols(table):
        return {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}

    if "banned" not in cols("users"):
        c.execute("ALTER TABLE users ADD COLUMN banned INTEGER NOT NULL DEFAULT 0")
    if "low_stock_alerted" not in cols("products"):
        c.execute(
            "ALTER TABLE products ADD COLUMN low_stock_alerted INTEGER NOT NULL DEFAULT 0"
        )
    if "status" not in cols("orders"):
        c.execute("ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
    # SMM / category columns on products
    pcols = cols("products")
    for col, ddl in [
        ("category_id", "ALTER TABLE products ADD COLUMN category_id INTEGER"),
        ("ptype", "ALTER TABLE products ADD COLUMN ptype TEXT NOT NULL DEFAULT 'stock'"),
        ("description", "ALTER TABLE products ADD COLUMN description TEXT NOT NULL DEFAULT ''"),
        ("smm_service_id", "ALTER TABLE products ADD COLUMN smm_service_id INTEGER"),
        ("smm_min", "ALTER TABLE products ADD COLUMN smm_min INTEGER NOT NULL DEFAULT 0"),
        ("smm_max", "ALTER TABLE products ADD COLUMN smm_max INTEGER NOT NULL DEFAULT 0"),
        ("smm_refill", "ALTER TABLE products ADD COLUMN smm_refill INTEGER NOT NULL DEFAULT 0"),
        ("price_per_1000", "ALTER TABLE products ADD COLUMN price_per_1000 REAL NOT NULL DEFAULT 0"),
        ("smm_type", "ALTER TABLE products ADD COLUMN smm_type TEXT NOT NULL DEFAULT 'default'"),
    ]:
        if col not in pcols:
            c.execute(ddl)


# ----------------------------- users ---------------------------------------
def get_or_create_user(user_id: int, username: str, first_name: str) -> sqlite3.Row:
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        if row is None:
            c.execute(
                "INSERT INTO users (user_id, username, first_name, created_at) "
                "VALUES (?,?,?,?)",
                (user_id, username, first_name, int(time.time())),
            )
            row = c.execute(
                "SELECT * FROM users WHERE user_id=?", (user_id,)
            ).fetchone()
        else:
            c.execute(
                "UPDATE users SET username=?, first_name=? WHERE user_id=?",
                (username, first_name, user_id),
            )
        return row


def get_user(user_id: int):
    with _conn() as c:
        return c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()


def set_language(user_id: int, lang: str) -> None:
    with _conn() as c:
        c.execute("UPDATE users SET language=? WHERE user_id=?", (lang, user_id))


def add_balance(user_id: int, amount: float) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE users SET balance = balance + ? WHERE user_id=?",
            (amount, user_id),
        )


# ----------------------------- products ------------------------------------
def list_products(active_only: bool = True):
    q = "SELECT * FROM products"
    if active_only:
        q += " WHERE active=1"
    q += " ORDER BY position, id"
    with _conn() as c:
        return c.execute(q).fetchall()


def get_product(product_id: int):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM products WHERE id=?", (product_id,)
        ).fetchone()


def add_product(emoji: str, name: str, price: float, position: int = 0) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO products (emoji, name, price, position) VALUES (?,?,?,?)",
            (emoji, name, price, position),
        )
        return cur.lastrowid


def update_product(
    product_id: int,
    emoji: str | None = None,
    name: str | None = None,
    price: float | None = None,
    active: int | None = None,
    position: int | None = None,
) -> None:
    fields, params = [], []
    if emoji is not None:
        fields.append("emoji=?"); params.append(emoji)
    if name is not None:
        fields.append("name=?"); params.append(name)
    if price is not None:
        fields.append("price=?"); params.append(price)
    if active is not None:
        fields.append("active=?"); params.append(active)
    if position is not None:
        fields.append("position=?"); params.append(position)
    if not fields:
        return
    params.append(product_id)
    with _conn() as c:
        c.execute(f"UPDATE products SET {', '.join(fields)} WHERE id=?", params)


def delete_product(product_id: int) -> None:
    """Delete a product and all of its (unsold) stock."""
    with _conn() as c:
        c.execute("DELETE FROM stock WHERE product_id=?", (product_id,))
        c.execute("DELETE FROM products WHERE id=?", (product_id,))


def set_product_active(product_id: int, active: int) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE products SET active=? WHERE id=?", (active, product_id)
        )


def product_stock_count(product_id: int) -> int:
    with _conn() as c:
        row = c.execute(
            "SELECT COUNT(*) n FROM stock "
            "WHERE product_id=? AND sold=0 AND reserved=0",
            (product_id,),
        ).fetchone()
        return row["n"]


def product_sold_count(product_id: int) -> int:
    with _conn() as c:
        row = c.execute(
            "SELECT COUNT(*) n FROM stock WHERE product_id=? AND sold=1",
            (product_id,),
        ).fetchone()
        return row["n"]


def list_stock(product_id: int, available_only: bool = False):
    q = "SELECT * FROM stock WHERE product_id=?"
    if available_only:
        q += " AND sold=0 AND reserved=0"
    q += " ORDER BY id"
    with _conn() as c:
        return c.execute(q, (product_id,)).fetchall()


def delete_stock_item(stock_id: int) -> None:
    with _conn() as c:
        c.execute("DELETE FROM stock WHERE id=? AND sold=0", (stock_id,))


def add_stock(product_id: int, lines: list[str]) -> int:
    with _conn() as c:
        c.executemany(
            "INSERT INTO stock (product_id, content) VALUES (?,?)",
            [(product_id, ln) for ln in lines],
        )
        return len(lines)


# ----------------------------- purchase -------------------------------------
class OutOfStock(Exception):
    pass


class InsufficientBalance(Exception):
    pass


def purchase(user_id: int, product_id: int) -> sqlite3.Row:
    """Atomically buy one unit with balance: check balance + stock, deliver."""
    with _conn() as c:
        product = c.execute(
            "SELECT * FROM products WHERE id=?", (product_id,)
        ).fetchone()
        if product is None or not product["active"]:
            raise OutOfStock()

        user = c.execute(
            "SELECT * FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
        if user["balance"] < product["price"]:
            raise InsufficientBalance()

        item = c.execute(
            "SELECT * FROM stock WHERE product_id=? AND sold=0 AND reserved=0 "
            "ORDER BY id LIMIT 1",
            (product_id,),
        ).fetchone()
        if item is None:
            raise OutOfStock()

        c.execute("UPDATE stock SET sold=1 WHERE id=?", (item["id"],))
        c.execute(
            "UPDATE users SET balance = balance - ?, "
            "total_spent = total_spent + ?, total_orders = total_orders + 1 "
            "WHERE user_id=?",
            (product["price"], product["price"], user_id),
        )
        cur = c.execute(
            "INSERT INTO orders (user_id, product_id, name, price, content, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (
                user_id,
                product_id,
                product["name"],
                product["price"],
                item["content"],
                int(time.time()),
            ),
        )
        return c.execute(
            "SELECT * FROM orders WHERE id=?", (cur.lastrowid,)
        ).fetchone()


def reserve_stock_item(product_id: int):
    """Reserve one free stock item for a pending QRIS purchase. Returns the row or None."""
    with _conn() as c:
        product = c.execute(
            "SELECT * FROM products WHERE id=?", (product_id,)
        ).fetchone()
        if product is None or not product["active"]:
            return None
        item = c.execute(
            "SELECT * FROM stock WHERE product_id=? AND sold=0 AND reserved=0 "
            "ORDER BY id LIMIT 1",
            (product_id,),
        ).fetchone()
        if item is None:
            return None
        c.execute("UPDATE stock SET reserved=1 WHERE id=?", (item["id"],))
        return item


def release_stock_item(stock_id: int) -> None:
    """Release a reservation (e.g. payment cancelled/expired)."""
    with _conn() as c:
        c.execute(
            "UPDATE stock SET reserved=0 WHERE id=? AND sold=0", (stock_id,)
        )


def finalize_paid_order(user_id: int, product_id: int, stock_id: int) -> sqlite3.Row:
    """Convert a reserved item into a sold order after a successful QRIS payment."""
    with _conn() as c:
        product = c.execute(
            "SELECT * FROM products WHERE id=?", (product_id,)
        ).fetchone()
        item = c.execute("SELECT * FROM stock WHERE id=?", (stock_id,)).fetchone()
        c.execute("UPDATE stock SET sold=1, reserved=0 WHERE id=?", (stock_id,))
        c.execute(
            "UPDATE users SET total_spent = total_spent + ?, "
            "total_orders = total_orders + 1 WHERE user_id=?",
            (product["price"], user_id),
        )
        cur = c.execute(
            "INSERT INTO orders (user_id, product_id, name, price, content, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (
                user_id,
                product_id,
                product["name"],
                product["price"],
                item["content"],
                int(time.time()),
            ),
        )
        return c.execute(
            "SELECT * FROM orders WHERE id=?", (cur.lastrowid,)
        ).fetchone()


def list_orders(user_id: int, limit: int = 10):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()


# ----------------------------- deposits -------------------------------------
def create_deposit(
    user_id: int,
    order_id: str,
    amount: int,
    total_payment: int,
    payment_method: str,
    payment_number: str,
    expires_at: int,
) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO deposits (user_id, order_id, amount, total_payment, "
            "payment_method, payment_number, created_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                user_id,
                order_id,
                amount,
                total_payment,
                payment_method,
                payment_number,
                int(time.time()),
                expires_at,
            ),
        )
        return cur.lastrowid


def get_deposit_by_order(order_id: str):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM deposits WHERE order_id=?", (order_id,)
        ).fetchone()


def set_deposit_status(deposit_id: int, status: str) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE deposits SET status=? WHERE id=?", (status, deposit_id)
        )


def get_deposit(deposit_id: int):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM deposits WHERE id=?", (deposit_id,)
        ).fetchone()


# ------------------------- product payments (QRIS buy) ----------------------
def create_product_payment(
    user_id: int,
    order_id: str,
    product_id: int,
    stock_id: int,
    amount: int,
    total_payment: int,
    payment_method: str,
    payment_number: str,
    expires_at: int,
) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO product_payments (user_id, order_id, product_id, stock_id, "
            "amount, total_payment, payment_method, payment_number, created_at, expires_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                user_id,
                order_id,
                product_id,
                stock_id,
                amount,
                total_payment,
                payment_method,
                payment_number,
                int(time.time()),
                expires_at,
            ),
        )
        return cur.lastrowid


def get_product_payment(pay_id: int):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM product_payments WHERE id=?", (pay_id,)
        ).fetchone()


def get_product_payment_by_order(order_id: str):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM product_payments WHERE order_id=?", (order_id,)
        ).fetchone()


def set_product_payment_status(pay_id: int, status: str) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE product_payments SET status=? WHERE id=?", (status, pay_id)
        )


# ------------------------- admin dashboard stats ----------------------------
def count_users() -> int:
    with _conn() as c:
        return c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]


def count_orders() -> int:
    with _conn() as c:
        return c.execute("SELECT COUNT(*) n FROM orders").fetchone()["n"]


def total_revenue() -> int:
    with _conn() as c:
        row = c.execute("SELECT COALESCE(SUM(price),0) s FROM orders").fetchone()
        return int(row["s"])


def recent_orders(limit: int = 20):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def next_position() -> int:
    with _conn() as c:
        row = c.execute("SELECT COALESCE(MAX(position),-1)+1 p FROM products").fetchone()
        return row["p"]


# ----------------------------- user management -----------------------------
def list_users(limit: int = 100, offset: int = 0, search: str = ""):
    with _conn() as c:
        if search:
            like = f"%{search}%"
            return c.execute(
                "SELECT * FROM users WHERE username LIKE ? OR first_name LIKE ? "
                "OR CAST(user_id AS TEXT) LIKE ? ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (like, like, like, limit, offset),
            ).fetchall()
        return c.execute(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()


def set_balance(user_id: int, amount: float) -> None:
    with _conn() as c:
        c.execute("UPDATE users SET balance=? WHERE user_id=?", (amount, user_id))


def set_banned(user_id: int, banned: int) -> None:
    with _conn() as c:
        c.execute("UPDATE users SET banned=? WHERE user_id=?", (banned, user_id))


def is_banned(user_id: int) -> bool:
    row = get_user(user_id)
    return bool(row and row["banned"])


def all_user_ids():
    with _conn() as c:
        return [r["user_id"] for r in c.execute("SELECT user_id FROM users").fetchall()]


# ----------------------------- deposit history -----------------------------
def list_deposits(user_id: int, limit: int = 10):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM deposits WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()


# ----------------------------- low stock ------------------------------------
def get_low_stock_products(threshold: int):
    """Products at/under threshold that have NOT been alerted yet."""
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM products WHERE active=1 AND low_stock_alerted=0"
        ).fetchall()
    result = []
    for p in rows:
        if product_stock_count(p["id"]) <= threshold:
            result.append(p)
    return result


def set_low_stock_alerted(product_id: int, value: int) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE products SET low_stock_alerted=? WHERE id=?", (value, product_id)
        )


def reset_low_stock_flag_if_restocked(product_id: int, threshold: int) -> None:
    """Clear the alerted flag once stock rises back above threshold."""
    if product_stock_count(product_id) > threshold:
        set_low_stock_alerted(product_id, 0)


# ----------------------------- refund / order status ------------------------
def get_order(order_id: int):
    with _conn() as c:
        return c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def refund_order(order_id: int, restock: bool = True) -> dict | None:
    """Refund an order: credit the buyer and optionally return the item to stock.

    Returns a summary dict or None if the order can't be refunded.
    """
    with _conn() as c:
        order = c.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if order is None or order["status"] == "refunded":
            return None

        # credit the buyer
        c.execute(
            "UPDATE users SET balance = balance + ?, "
            "total_spent = MAX(total_spent - ?, 0), "
            "total_orders = MAX(total_orders - 1, 0) WHERE user_id=?",
            (order["price"], order["price"], order["user_id"]),
        )
        # return the exact item to stock as a fresh available row
        if restock:
            c.execute(
                "INSERT INTO stock (product_id, content, sold, reserved) "
                "VALUES (?,?,0,0)",
                (order["product_id"], order["content"]),
            )
        c.execute("UPDATE orders SET status='refunded' WHERE id=?", (order_id,))
        return {
            "user_id": order["user_id"],
            "price": order["price"],
            "name": order["name"],
            "product_id": order["product_id"],
        }


# ----------------------------- sales report ---------------------------------
def sales_by_day(days: int = 14):
    """Return [(YYYY-MM-DD, orders, revenue)] for active (non-refunded) orders."""
    since = int(time.time()) - days * 86400
    with _conn() as c:
        return c.execute(
            "SELECT date(created_at,'unixepoch','localtime') d, "
            "COUNT(*) n, COALESCE(SUM(price),0) rev "
            "FROM orders WHERE status!='refunded' AND created_at>=? "
            "GROUP BY d ORDER BY d DESC",
            (since,),
        ).fetchall()


def sales_by_product():
    with _conn() as c:
        return c.execute(
            "SELECT name, COUNT(*) n, COALESCE(SUM(price),0) rev "
            "FROM orders WHERE status!='refunded' "
            "GROUP BY product_id ORDER BY rev DESC"
        ).fetchall()


def all_orders_for_export():
    with _conn() as c:
        return c.execute(
            "SELECT id, user_id, name, price, status, created_at "
            "FROM orders ORDER BY id DESC"
        ).fetchall()


# ----------------------------- audit log ------------------------------------
def add_audit(actor: str, action: str, detail: str = "") -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO audit_logs (actor, action, detail, created_at) "
            "VALUES (?,?,?,?)",
            (actor, action, detail, int(time.time())),
        )


def list_audit(limit: int = 100):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


# ----------------------------- categories -----------------------------------
def list_categories():
    with _conn() as c:
        return c.execute(
            "SELECT * FROM categories ORDER BY position, id"
        ).fetchall()


def get_category(category_id: int):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM categories WHERE id=?", (category_id,)
        ).fetchone()


def get_category_by_name(name: str):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM categories WHERE name=? COLLATE NOCASE", (name,)
        ).fetchone()


def add_category(name: str, emoji: str = "", position: int = 0) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO categories (name, emoji, position) VALUES (?,?,?)",
            (name, emoji, position),
        )
        return cur.lastrowid


def update_category(category_id: int, name: str = None, emoji: str = None,
                    position: int = None) -> None:
    fields, params = [], []
    if name is not None:
        fields.append("name=?"); params.append(name)
    if emoji is not None:
        fields.append("emoji=?"); params.append(emoji)
    if position is not None:
        fields.append("position=?"); params.append(position)
    if not fields:
        return
    params.append(category_id)
    with _conn() as c:
        c.execute(f"UPDATE categories SET {', '.join(fields)} WHERE id=?", params)


def delete_category(category_id: int) -> None:
    """Delete a category; its products become uncategorized."""
    with _conn() as c:
        c.execute("UPDATE products SET category_id=NULL WHERE category_id=?", (category_id,))
        c.execute("DELETE FROM categories WHERE id=?", (category_id,))


def next_category_position() -> int:
    with _conn() as c:
        row = c.execute("SELECT COALESCE(MAX(position),-1)+1 p FROM categories").fetchone()
        return row["p"]


def list_products_by_category(category_id, active_only: bool = True):
    q = "SELECT * FROM products WHERE "
    q += "category_id IS NULL" if category_id is None else "category_id=?"
    if active_only:
        q += " AND active=1"
    q += " ORDER BY position, id"
    params = () if category_id is None else (category_id,)
    with _conn() as c:
        return c.execute(q, params).fetchall()


def count_products_in_category(category_id, active_only: bool = True) -> int:
    return len(list_products_by_category(category_id, active_only))


# ----------------------------- SMM products ---------------------------------
def add_smm_product(
    name: str,
    price_per_1000: float,
    smm_service_id: int,
    smm_min: int,
    smm_max: int,
    smm_refill: int,
    category_id=None,
    emoji: str = "",
    description: str = "",
    position: int = 0,
    smm_type: str = "default",
) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO products (emoji, name, price, active, position, "
            "category_id, ptype, description, smm_service_id, smm_min, smm_max, "
            "smm_refill, price_per_1000, smm_type) "
            "VALUES (?,?,?,1,?,?,'smm',?,?,?,?,?,?,?)",
            (emoji, name, 0, position, category_id, description, smm_service_id,
             smm_min, smm_max, smm_refill, price_per_1000, smm_type),
        )
        return cur.lastrowid


def set_product_category(product_id: int, category_id) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE products SET category_id=? WHERE id=?", (category_id, product_id)
        )


def update_smm_product(
    product_id: int,
    emoji: str | None = None,
    name: str | None = None,
    price_per_1000: float | None = None,
    smm_service_id: int | None = None,
    smm_min: int | None = None,
    smm_max: int | None = None,
    smm_refill: int | None = None,
    description: str | None = None,
    category_id=-1,
    smm_type: str | None = None,
) -> None:
    fields, params = [], []
    if emoji is not None:
        fields.append("emoji=?"); params.append(emoji)
    if name is not None:
        fields.append("name=?"); params.append(name)
    if price_per_1000 is not None:
        fields.append("price_per_1000=?"); params.append(price_per_1000)
    if smm_service_id is not None:
        fields.append("smm_service_id=?"); params.append(smm_service_id)
    if smm_min is not None:
        fields.append("smm_min=?"); params.append(smm_min)
    if smm_max is not None:
        fields.append("smm_max=?"); params.append(smm_max)
    if smm_refill is not None:
        fields.append("smm_refill=?"); params.append(smm_refill)
    if description is not None:
        fields.append("description=?"); params.append(description)
    if smm_type is not None:
        fields.append("smm_type=?"); params.append(smm_type)
    if category_id != -1:
        fields.append("category_id=?"); params.append(category_id)
    if not fields:
        return
    params.append(product_id)
    with _conn() as c:
        c.execute(f"UPDATE products SET {', '.join(fields)} WHERE id=?", params)


# ----------------------------- SMM orders -----------------------------------
def create_smm_order(user_id: int, product_id: int, name: str, target: str,
                     quantity: int, price: float) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO smm_orders (user_id, product_id, name, target, quantity, "
            "price, created_at) VALUES (?,?,?,?,?,?,?)",
            (user_id, product_id, name, target, quantity, price, int(time.time())),
        )
        return cur.lastrowid


def charge_and_create_smm_order(user_id: int, product_id: int, name: str,
                                target: str, quantity: int, price: float) -> int:
    """Atomically deduct the buyer's balance and create a pending SMM order.

    The customer's internal balance is charged up front (the money is already
    yours from earlier deposits). The bot then sends the order to the upstream
    SMM panel, which spends YOUR provider deposit. Raises InsufficientBalance
    if the buyer can't cover the price.
    """
    with _conn() as c:
        user = c.execute(
            "SELECT * FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
        if user is None or user["balance"] < price:
            raise InsufficientBalance()
        c.execute(
            "UPDATE users SET balance = balance - ?, "
            "total_spent = total_spent + ?, total_orders = total_orders + 1 "
            "WHERE user_id=?",
            (price, price, user_id),
        )
        cur = c.execute(
            "INSERT INTO smm_orders (user_id, product_id, name, target, quantity, "
            "price, created_at) VALUES (?,?,?,?,?,?,?)",
            (user_id, product_id, name, target, quantity, price, int(time.time())),
        )
        return cur.lastrowid


def refund_smm_order(smm_id: int) -> None:
    """Return the charged price to the buyer (used when the provider rejects)."""
    with _conn() as c:
        o = c.execute("SELECT * FROM smm_orders WHERE id=?", (smm_id,)).fetchone()
        if o is None or o["status"] == "refunded":
            return
        c.execute(
            "UPDATE users SET balance = balance + ?, "
            "total_spent = MAX(total_spent - ?, 0), "
            "total_orders = MAX(total_orders - 1, 0) WHERE user_id=?",
            (o["price"], o["price"], o["user_id"]),
        )
        c.execute("UPDATE smm_orders SET status='refunded' WHERE id=?", (smm_id,))


def set_smm_provider_order(smm_id: int, provider_order: str, status: str) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE smm_orders SET provider_order=?, status=? WHERE id=?",
            (provider_order, status, smm_id),
        )


def set_smm_status(smm_id: int, status: str) -> None:
    with _conn() as c:
        c.execute("UPDATE smm_orders SET status=? WHERE id=?", (status, smm_id))


def set_smm_refill(smm_id: int, refill_id: str) -> None:
    with _conn() as c:
        c.execute("UPDATE smm_orders SET refill_id=? WHERE id=?", (refill_id, smm_id))


def get_smm_order(smm_id: int):
    with _conn() as c:
        return c.execute("SELECT * FROM smm_orders WHERE id=?", (smm_id,)).fetchone()


def list_smm_orders(user_id: int, limit: int = 10):
    with _conn() as c:
        return c.execute(
            "SELECT * FROM smm_orders WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()


def active_smm_orders():
    """Orders still in flight that should be polled."""
    with _conn() as c:
        return c.execute(
            "SELECT * FROM smm_orders WHERE status IN "
            "('pending','processing','In progress','Processing','partial') "
            "AND provider_order IS NOT NULL"
        ).fetchall()
