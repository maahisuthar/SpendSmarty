from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import parse_amount, parse_date, PAYMENT_METHODS

transactions_bp = Blueprint("transactions", __name__, url_prefix="/transactions")


def _validate_category(cursor, category_id, tx_type, user_id):
    """Ensure category exists, belongs to user or is default, and matches tx_type."""
    cursor.execute(
        """
        SELECT id, name, type
        FROM categories
        WHERE id = %s AND type = %s AND (user_id IS NULL OR user_id = %s)
        """,
        (category_id, tx_type, user_id),
    )
    return cursor.fetchone()


@transactions_bp.route("/")
@login_required
def index():
    """List transactions with search and multi-criteria filtering."""
    user_id = session["user_id"]
    search = request.args.get("search", "").strip()
    tx_type = request.args.get("type", "").strip()
    category_id = request.args.get("category_id", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    db = get_db()
    query = """
        SELECT t.id, t.title, t.amount, t.type, t.transaction_date,
               t.payment_method, t.description, t.category_id,
               c.name AS category_name, c.icon AS category_icon, c.color AS category_color
        FROM transactions t
        JOIN categories c ON t.category_id = c.id
        WHERE t.user_id = %s
    """
    params = [user_id]

    if search:
        like_term = f"%{search}%"
        query += " AND (t.title ILIKE %s OR t.description ILIKE %s OR t.payment_method ILIKE %s OR c.name ILIKE %s)"
        params.extend([like_term, like_term, like_term, like_term])

    if tx_type in ("income", "expense"):
        query += " AND t.type = %s"
        params.append(tx_type)

    if category_id.isdigit():
        query += " AND t.category_id = %s"
        params.append(int(category_id))

    parsed_start = parse_date(start_date)
    if parsed_start:
        query += " AND t.transaction_date >= %s"
        params.append(parsed_start.isoformat())
        start_date = parsed_start.isoformat()
    else:
        start_date = ""

    parsed_end = parse_date(end_date)
    if parsed_end:
        query += " AND t.transaction_date <= %s"
        params.append(parsed_end.isoformat())
        end_date = parsed_end.isoformat()
    else:
        end_date = ""

    query += " ORDER BY t.transaction_date DESC, t.id DESC"

    with db.cursor() as cursor:
        cursor.execute(query, params)
        transactions = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, name, type, icon, color
            FROM categories
            WHERE user_id IS NULL OR user_id = %s
            ORDER BY type, name
            """,
            (user_id,),
        )
        categories = cursor.fetchall()

    filtered_income = sum(float(t["amount"]) for t in transactions if t["type"] == "income")
    filtered_expense = sum(float(t["amount"]) for t in transactions if t["type"] == "expense")

    return render_template(
        "transactions.html",
        transactions=transactions,
        categories=categories,
        payment_methods=PAYMENT_METHODS,
        today=date.today().isoformat(),
        filters={
            "search": search,
            "type": tx_type,
            "category_id": category_id,
            "start_date": start_date,
            "end_date": end_date,
        },
        totals={
            "income": filtered_income,
            "expense": filtered_expense,
            "net": filtered_income - filtered_expense,
            "count": len(transactions),
        },
    )


@transactions_bp.route("/add", methods=["POST"])
@login_required
def add():
    """Create a new income or expense transaction."""
    user_id = session["user_id"]
    next_url = request.form.get("next", "")
    redirect_target = (
        next_url
        if next_url.startswith("/") and not next_url.startswith("//")
        else url_for("transactions.index")
    )

    title = request.form.get("title", "").strip()
    amount = parse_amount(request.form.get("amount"))
    tx_type = request.form.get("type", "").strip().lower()
    category_id = request.form.get("category_id", "").strip()
    tx_date = parse_date(request.form.get("transaction_date"))
    payment_method = request.form.get("payment_method", "UPI").strip()
    description = request.form.get("description", "").strip()

    if not title or len(title) > 150:
        flash("Please enter a valid transaction title (1–150 characters).", "danger")
        return redirect(redirect_target)

    if amount is None:
        flash("Amount must be a valid number greater than 0.", "danger")
        return redirect(redirect_target)

    if tx_type not in ("income", "expense"):
        flash("Transaction type must be Income or Expense.", "danger")
        return redirect(redirect_target)

    if not category_id.isdigit():
        flash("Please select a valid category.", "danger")
        return redirect(redirect_target)

    if tx_date is None:
        flash("Please select a valid transaction date.", "danger")
        return redirect(redirect_target)

    if payment_method not in PAYMENT_METHODS:
        payment_method = "Other"

    db = get_db()
    with db.cursor() as cursor:
        cat = _validate_category(cursor, int(category_id), tx_type, user_id)
        if not cat:
            flash("Selected category does not match the transaction type.", "danger")
            return redirect(redirect_target)

        cursor.execute(
            """
            INSERT INTO transactions
                (user_id, category_id, title, amount, type, transaction_date, payment_method, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                int(category_id),
                title,
                str(amount),
                tx_type,
                tx_date.isoformat(),
                payment_method,
                description or None,
            ),
        )
    db.commit()
    flash(f"{tx_type.capitalize()} '{title}' added successfully.", "success")
    return redirect(redirect_target)


@transactions_bp.route("/edit/<int:tx_id>", methods=["POST"])
@login_required
def edit(tx_id):
    """Update an existing transaction owned by the current user."""
    user_id = session["user_id"]
    title = request.form.get("title", "").strip()
    amount = parse_amount(request.form.get("amount"))
    tx_type = request.form.get("type", "").strip().lower()
    category_id = request.form.get("category_id", "").strip()
    tx_date = parse_date(request.form.get("transaction_date"))
    payment_method = request.form.get("payment_method", "UPI").strip()
    description = request.form.get("description", "").strip()

    if not title or len(title) > 150:
        flash("Please enter a valid transaction title.", "danger")
        return redirect(url_for("transactions.index"))

    if amount is None:
        flash("Amount must be greater than 0.", "danger")
        return redirect(url_for("transactions.index"))

    if tx_type not in ("income", "expense") or not category_id.isdigit() or tx_date is None:
        flash("Please fill all required fields with valid values.", "danger")
        return redirect(url_for("transactions.index"))

    if payment_method not in PAYMENT_METHODS:
        payment_method = "Other"

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT id FROM transactions WHERE id = %s AND user_id = %s",
            (tx_id, user_id),
        )
        if not cursor.fetchone():
            flash("Transaction not found or access denied.", "danger")
            return redirect(url_for("transactions.index"))

        cat = _validate_category(cursor, int(category_id), tx_type, user_id)
        if not cat:
            flash("Selected category does not match the transaction type.", "danger")
            return redirect(url_for("transactions.index"))

        cursor.execute(
            """
            UPDATE transactions
            SET title = %s,
                amount = %s,
                type = %s,
                category_id = %s,
                transaction_date = %s,
                payment_method = %s,
                description = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                title,
                str(amount),
                tx_type,
                int(category_id),
                tx_date.isoformat(),
                payment_method,
                description or None,
                tx_id,
                user_id,
            ),
        )
    db.commit()
    flash(f"Transaction '{title}' updated successfully.", "success")
    return redirect(url_for("transactions.index"))


@transactions_bp.route("/delete/<int:tx_id>", methods=["POST"])
@login_required
def delete(tx_id):
    """Delete a transaction owned by the current user."""
    user_id = session["user_id"]
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "DELETE FROM transactions WHERE id = %s AND user_id = %s",
            (tx_id, user_id),
        )
        deleted = cursor.rowcount
    db.commit()

    if deleted:
        flash("Transaction deleted successfully.", "success")
    else:
        flash("Transaction not found or access denied.", "danger")
    return redirect(url_for("transactions.index"))
