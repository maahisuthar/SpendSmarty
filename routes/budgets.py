from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import parse_month_year, month_bounds, month_label, parse_amount

budgets_bp = Blueprint("budgets", __name__, url_prefix="/budgets")


def _budget_status(spent, limit_amt):
    """Compute percentage, remaining, bar width, and alert status."""
    pct = round((spent / limit_amt) * 100, 1) if limit_amt > 0 else 0.0
    if pct >= 100:
        status = "exceeded"
    elif pct >= 80:
        status = "warning"
    else:
        status = "ok"
    return {
        "spent": spent,
        "limit": limit_amt,
        "remaining": limit_amt - spent,
        "percentage": pct,
        "bar_width": min(pct, 100.0),
        "status": status,
    }


@budgets_bp.route("/")
@login_required
def index():
    """Display overall monthly budget and category-wise budgets with utilization."""
    user_id = session["user_id"]
    selected_month = parse_month_year(request.args.get("month"))
    start_date, end_date = month_bounds(selected_month)

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total_spent
            FROM transactions
            WHERE user_id = %s
              AND type = 'expense'
              AND transaction_date BETWEEN %s AND %s
            """,
            (user_id, start_date, end_date),
        )
        total_month_spent = float(cursor.fetchone()["total_spent"])

        cursor.execute(
            """
            SELECT category_id, COALESCE(SUM(amount), 0) AS spent
            FROM transactions
            WHERE user_id = %s
              AND type = 'expense'
              AND transaction_date BETWEEN %s AND %s
            GROUP BY category_id
            """,
            (user_id, start_date, end_date),
        )
        spent_by_cat = {row["category_id"]: float(row["spent"]) for row in cursor.fetchall()}

        cursor.execute(
            """
            SELECT b.id, b.is_overall, b.category_id, b.amount, b.month_year,
                   c.name AS category_name, c.icon AS category_icon, c.color AS category_color
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s AND b.month_year = %s
            ORDER BY b.is_overall DESC, c.name ASC
            """,
            (user_id, selected_month),
        )
        rows = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, name, icon, color
            FROM categories
            WHERE type = 'expense' AND (user_id IS NULL OR user_id = %s)
            ORDER BY name
            """,
            (user_id,),
        )
        expense_categories = cursor.fetchall()

    overall_budget = None
    category_budgets = []
    alerts = []

    for row in rows:
        limit_amt = float(row["amount"])
        if row["is_overall"]:
            metrics = _budget_status(total_month_spent, limit_amt)
            overall_budget = {
                "id": row["id"],
                "name": "Total Monthly Budget",
                **metrics,
            }
            if metrics["status"] == "exceeded":
                alerts.append(
                    {
                        "level": "danger",
                        "message": f"Your overall monthly budget is exceeded ({metrics['percentage']}% used).",
                    }
                )
            elif metrics["status"] == "warning":
                alerts.append(
                    {
                        "level": "warning",
                        "message": f"You have used {metrics['percentage']}% of your total monthly budget.",
                    }
                )
        else:
            cat_spent = spent_by_cat.get(row["category_id"], 0.0)
            metrics = _budget_status(cat_spent, limit_amt)
            item = {
                "id": row["id"],
                "category_id": row["category_id"],
                "name": row["category_name"],
                "icon": row["category_icon"],
                "color": row["category_color"],
                **metrics,
            }
            category_budgets.append(item)
            if metrics["status"] == "exceeded":
                alerts.append(
                    {
                        "level": "danger",
                        "message": f"Budget exceeded for {row['category_name']} ({metrics['percentage']}% used).",
                    }
                )
            elif metrics["status"] == "warning":
                alerts.append(
                    {
                        "level": "warning",
                        "message": f"{row['category_name']} spending has reached {metrics['percentage']}% of its budget.",
                    }
                )

    allocated_sum = sum(b["limit"] for b in category_budgets)

    return render_template(
        "budgets.html",
        selected_month=selected_month,
        selected_month_label=month_label(selected_month),
        overall_budget=overall_budget,
        category_budgets=category_budgets,
        expense_categories=expense_categories,
        total_month_spent=total_month_spent,
        allocated_sum=allocated_sum,
        alerts=alerts,
    )


@budgets_bp.route("/save", methods=["POST"])
@login_required
def save():
    """Create or update an overall monthly budget or category-wise budget."""
    user_id = session["user_id"]
    month_year = parse_month_year(request.form.get("month_year"))
    scope = request.form.get("scope", "category").strip()
    amount = parse_amount(request.form.get("amount"))

    redirect_url = url_for("budgets.index", month=month_year)

    if amount is None:
        flash("Budget amount must be greater than 0.", "danger")
        return redirect(redirect_url)

    db = get_db()
    with db.cursor() as cursor:
        if scope == "overall":
            cursor.execute(
                """
                SELECT id FROM budgets
                WHERE user_id = %s AND month_year = %s AND is_overall = TRUE
                """,
                (user_id, month_year),
            )
            existing = cursor.fetchone()
            if existing:
                cursor.execute(
                    "UPDATE budgets SET amount = %s WHERE id = %s AND user_id = %s",
                    (str(amount), existing["id"], user_id),
                )
                flash("Total monthly budget updated.", "success")
            else:
                cursor.execute(
                    """
                    INSERT INTO budgets (user_id, category_id, is_overall, month_year, amount)
                    VALUES (%s, NULL, TRUE, %s, %s)
                    """,
                    (user_id, month_year, str(amount)),
                )
                flash("Total monthly budget created.", "success")
        else:
            category_id = request.form.get("category_id", "").strip()
            if not category_id.isdigit():
                flash("Please select a valid expense category.", "danger")
                return redirect(redirect_url)

            cursor.execute(
                """
                SELECT id, name FROM categories
                WHERE id = %s AND type = 'expense' AND (user_id IS NULL OR user_id = %s)
                """,
                (int(category_id), user_id),
            )
            category = cursor.fetchone()
            if not category:
                flash("Selected expense category is invalid.", "danger")
                return redirect(redirect_url)

            cursor.execute(
                """
                SELECT id FROM budgets
                WHERE user_id = %s AND month_year = %s AND is_overall = FALSE AND category_id = %s
                """,
                (user_id, month_year, int(category_id)),
            )
            existing = cursor.fetchone()
            if existing:
                cursor.execute(
                    "UPDATE budgets SET amount = %s WHERE id = %s AND user_id = %s",
                    (str(amount), existing["id"], user_id),
                )
                flash(f"Budget for {category['name']} updated.", "success")
            else:
                cursor.execute(
                    """
                    INSERT INTO budgets (user_id, category_id, is_overall, month_year, amount)
                    VALUES (%s, %s, FALSE, %s, %s)
                    """,
                    (user_id, int(category_id), month_year, str(amount)),
                )
                flash(f"Budget for {category['name']} saved.", "success")

    db.commit()
    return redirect(redirect_url)


@budgets_bp.route("/delete/<int:budget_id>", methods=["POST"])
@login_required
def delete(budget_id):
    """Delete a budget entry owned by the user."""
    user_id = session["user_id"]
    month_year = parse_month_year(request.form.get("month_year"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "DELETE FROM budgets WHERE id = %s AND user_id = %s",
            (budget_id, user_id),
        )
        deleted = cursor.rowcount
    db.commit()

    if deleted:
        flash("Budget removed successfully.", "success")
    else:
        flash("Budget not found or access denied.", "danger")
    return redirect(url_for("budgets.index", month=month_year))
