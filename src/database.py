import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH=Path(__file__).resolve().parents[1]/"data"/"shop.db"
TODAY="2026-12-15"
REFUND_FROM="2026-12-01"

@contextmanager
def connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        with conn:
            yield conn
    finally:
        conn.close()


def get_courses(db_path=DB_PATH):
    with connect(db_path) as conn:
        rows=conn.execute("SELECT * FROM courses ORDER BY start_date").fetchall()
        return [dict(row) for row in rows]


ORDER_QUERY = """
    SELECT
        o.id AS order_id,
        c.email,
        co.title AS course,
        co.start_date,
        co.status AS course_status,
        o.amount,
        o.status,
        o.created_at,
        o.progress_pct,
        cert.created_at AS certificate_date
    FROM orders o
    JOIN customers c ON o.customer_id = c.id
    JOIN courses co ON o.course_id = co.id
    LEFT JOIN certificates cert ON cert.order_id = o.id
"""


def get_orders(email, db_path=DB_PATH):
    if not email:
        return []

    with connect(db_path) as conn:
        rows=conn.execute(ORDER_QUERY + " WHERE LOWER(c.email) = LOWER(?)", (email.strip(),)).fetchall()
        return [dict(row) for row in rows]


def _get_order(conn, email, order_id):
    if not email:
        return None

    row = conn.execute(
        ORDER_QUERY + """
        WHERE LOWER(c.email) = LOWER(?)
        AND o.id = ?
        """,
        (email.strip(), order_id)
    ).fetchone()

    return dict(row) if row else None


def get_order(email, order_id, db_path=DB_PATH):
    with connect(db_path) as conn:
        return _get_order(conn, email, order_id)


def _refund_eligibility(order):
    if order is None:
        return {"eligible": False, "reason": "order_not_found"}

    if order["status"] != "paid":
        return {"eligible": False, "reason": "order_not_paid"}

    if order["start_date"] > TODAY:
        return {"eligible": True, "amount": order["amount"]}

    if (order["created_at"] >= REFUND_FROM and order["progress_pct"] < 30):
        return {"eligible": True, "amount": order["amount"]}

    return {"eligible": False, "reason": "refund_not_allowed"}


def check_refund(email, order_id, db_path=DB_PATH):
    order = get_order(email, order_id, db_path)
    return _refund_eligibility(order)


def create_refund(
    email,
    order_id,
    reason="По запросу клиента",
    db_path=DB_PATH
):
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        order=_get_order(conn, email, order_id)
        eligibility = _refund_eligibility(order)

        if not eligibility["eligible"]:
            return {"success": False, **eligibility}

        amount = eligibility["amount"]

        conn.execute(
            """
            INSERT INTO refunds (order_id, amount, created_at, reason)
            VALUES (?, ?, ?, ?)
            """,
            (order_id, amount, TODAY, reason)
        )
        conn.execute("UPDATE orders SET status = ? WHERE id = ?", ("refunded", order_id))

        return { "success": True, "order_id": order_id, "amount": amount, "status": "refunded"}


def issue_certificate(email, order_id, db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        order = _get_order(conn, email, order_id)

        if order is None:
            return {"success": False, "reason": "order_not_found"}

        if order["certificate_date"]:
            return {"success": True, "status": "already_issued", "created_at": order["certificate_date"]}

        if order["status"] != "paid" or order["progress_pct"] < 80:
            return {"success": False, "reason": "certificate_not_allowed"}

        conn.execute(
            """
            INSERT INTO certificates (order_id, created_at)
            VALUES (?, ?)
            """,
            (order_id, TODAY)
        )

        return {"success": True, "order_id": order_id, "status": "issued", "created_at": TODAY}