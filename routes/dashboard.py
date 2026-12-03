import calendar
from datetime import date
from flask import Blueprint, render_template, request, session, jsonify

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import (
    parse_month_year,
    month_bounds,
    month_label,
    recent_months,
    PAYMENT_METHODS,
)

dashboard_bp = Blueprint("dashboard", __name__)


def _build_dashboard_payload(user_id, selected_month):
    """Query all real-time dashboard metrics, charts, budgets, and activity for a user."""
    db = get_db()
    start_date, end_date = month_bounds(selected_month)
    months_list = recent_months(selected_month, count=6)
    range_start, _ = month_bounds(months_list[0])

    with db.cursor() as cursor:
        # 1. All-time Total Balance
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS all_income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS all_expense
            FROM transactions
            WHERE user_id = %s
            """,
            (user_id,),
        )
        all_totals = cursor.fetchone()
        total_balance = float(all_totals["all_income"]) - float(all_totals["all_expense"])

        # 2. Selected month Income & Expenses
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS month_income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS month_expense
            FROM transactions
            WHERE user_id = %s AND transaction_date BETWEEN %s AND %s
            """,
            (user_id, start_date, end_date),
        )
        month_totals = cursor.fetchone()
        total_income = float(month_totals["month_income"])
        total_expenses = float(month_totals["month_expense"])
        monthly_savings = total_income - total_expenses
        savings_rate = (
            round((monthly_savings / total_income) * 100, 1) if total_income > 0 else 0.0
        )

        # 3. 6-month Income vs Expenses chart
        cursor.execute(
            """
            SELECT
                TO_CHAR(transaction_date, 'YYYY-MM') AS ym,
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS expense
            FROM transactions
            WHERE user_id = %s AND transaction_date BETWEEN %s AND %s
            GROUP BY ym
            """,
            (user_id, range_start, end_date),
        )
        monthly_map = {row["ym"]: row for row in cursor.fetchall()}

        income_vs_expense = {
            "labels": [],
            "income": [],
            "expenses": [],
        }
        for ym in months_list:
            y, m = map(int, ym.split("-"))
            income_vs_expense["labels"].append(date(y, m, 1).strftime("%b %Y"))
            row = monthly_map.get(ym)
            income_vs_expense["income"].append(float(row["income"]) if row else 0.0)
            income_vs_expense["expenses"].append(float(row["expense"]) if row else 0.0)

        # 4. Daily spending trend for the selected month
        year, month = map(int, selected_month.split("-"))
        days_in_month = calendar.monthrange(year, month)[1]
        cursor.execute(
            """
            SELECT EXTRACT(DAY FROM transaction_date)::int AS day_num,
                   COALESCE(SUM(amount), 0) AS spent
            FROM transactions
            WHERE user_id = %s
              AND type = 'expense'
              AND transaction_date BETWEEN %s AND %s
            GROUP BY day_num
            ORDER BY day_num
            """,
            (user_id, start_date, end_date),
        )
        daily_map = {row["day_num"]: float(row["spent"]) for row in cursor.fetchall()}
        spending_trend = {
            "labels": [str(d) for d in range(1, days_in_month + 1)],
            "values": [daily_map.get(d, 0.0) for d in range(1, days_in_month + 1)],
        }

        # 5. Expense distribution by category for selected month
        cursor.execute(
            """
            SELECT c.name, c.color, COALESCE(SUM(t.amount), 0) AS total
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = %s
              AND t.type = 'expense'
              AND t.transaction_date BETWEEN %s AND %s
            GROUP BY c.id, c.name, c.color
            ORDER BY total DESC
            """,
            (user_id, start_date, end_date),
        )
        cat_rows = cursor.fetchall()
        category_distribution = {
            "labels": [r["name"] for r in cat_rows],
            "values": [float(r["total"]) for r in cat_rows],
            "colors": [r["color"] for r in cat_rows],
        }

        # 6. Recent transactions (selected month, latest 6)
        cursor.execute(
            """
            SELECT t.id, t.title, t.amount, t.type, t.transaction_date,
                   t.payment_method, t.description,
                   c.name AS category_name, c.icon AS category_icon, c.color AS category_color
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = %s AND t.transaction_date BETWEEN %s AND %s
            ORDER BY t.transaction_date DESC, t.id DESC
            LIMIT 6
            """,
            (user_id, start_date, end_date),
        )
        recent_transactions = cursor.fetchall()

        # 7. Budget usage summary for selected month
        cursor.execute(
            """
            SELECT b.id, b.is_overall, b.category_id, b.amount,
                   c.name AS category_name, c.color AS category_color
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s AND b.month_year = %s
            ORDER BY b.is_overall DESC, b.amount DESC
            """,
            (user_id, selected_month),
        )
        budget_rows = cursor.fetchall()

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
        spent_by_cat = {r["category_id"]: float(r["spent"]) for r in cursor.fetchall()}

        overall_budget = None
        category_budgets = []
        for b in budget_rows:
            limit_amt = float(b["amount"])
            if b["is_overall"]:
                spent_amt = total_expenses
            else:
                spent_amt = spent_by_cat.get(b["category_id"], 0.0)
            pct = round((spent_amt / limit_amt) * 100, 1) if limit_amt > 0 else 0.0
            status = "ok"
            if pct >= 100:
                status = "exceeded"
            elif pct >= 80:
                status = "warning"
            item = {
                "id": b["id"],
                "name": "Total Monthly Budget" if b["is_overall"] else b["category_name"],
                "color": "#10B981" if b["is_overall"] else (b["category_color"] or "#64748B"),
                "limit": limit_amt,
                "spent": spent_amt,
                "remaining": limit_amt - spent_amt,
                "percentage": pct,
                "bar_width": min(pct, 100.0),
                "status": status,
                "is_overall": bool(b["is_overall"]),
            }
            if b["is_overall"]:
                overall_budget = item
            else:
                category_budgets.append(item)

        # 8. Recent activity feed (latest transactions + goals)
        cursor.execute(
            """
            SELECT t.title, t.amount, t.type, t.transaction_date AS activity_date,
                   c.name AS category_name
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = %s
            ORDER BY t.created_at DESC, t.id DESC
            LIMIT 4
            """,
            (user_id,),
        )
        recent_tx_activity = cursor.fetchall()

        cursor.execute(
            """
            SELECT goal_name, current_amount, target_amount, updated_at
            FROM savings_goals
            WHERE user_id = %s
            ORDER BY updated_at DESC
            LIMIT 3
            """,
            (user_id,),
        )
        recent_goals = cursor.fetchall()

        # 9. Categories for quick add modal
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

    recent_activity = []
    for tx in recent_tx_activity:
        recent_activity.append(
            {
                "kind": tx["type"],
                "title": tx["title"],
                "subtitle": f"{tx['category_name']} • {tx['activity_date'].strftime('%d %b %Y')}",
                "amount": float(tx["amount"]),
            }
        )
    for g in recent_goals:
        pct = (
            round((float(g["current_amount"]) / float(g["target_amount"])) * 100, 1)
            if float(g["target_amount"]) > 0
            else 0.0
        )
        recent_activity.append(
            {
                "kind": "goal",
                "title": f"Goal: {g['goal_name']}",
                "subtitle": f"{pct}% of target saved",
                "amount": float(g["current_amount"]),
            }
        )

    return {
        "selected_month": selected_month,
        "selected_month_label": month_label(selected_month),
        "summary": {
            "total_balance": total_balance,
            "total_income": total_income,
            "total_expenses": total_expenses,
            "monthly_savings": monthly_savings,
            "savings_rate": savings_rate,
        },
        "charts": {
            "income_vs_expense": income_vs_expense,
            "spending_trend": spending_trend,
            "category_distribution": category_distribution,
        },
        "recent_transactions": recent_transactions,
        "overall_budget": overall_budget,
        "category_budgets": category_budgets[:4],
        "recent_activity": recent_activity[:6],
        "categories": categories,
    }


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the main SpendSmart dashboard."""
    selected_month = parse_month_year(request.args.get("month"))
    data = _build_dashboard_payload(session["user_id"], selected_month)
    return render_template(
        "dashboard.html",
        data=data,
        payment_methods=PAYMENT_METHODS,
        today=date.today().isoformat(),
    )


@dashboard_bp.route("/api/dashboard-data")
@login_required
def api_dashboard_data():
    """Return dashboard JSON payload for dynamic chart updates."""
    selected_month = parse_month_year(request.args.get("month"))
    data = _build_dashboard_payload(session["user_id"], selected_month)
    # Serialize date objects in recent_transactions
    serialized_tx = []
    for tx in data["recent_transactions"]:
        tx_copy = dict(tx)
        tx_copy["amount"] = float(tx_copy["amount"])
        tx_copy["transaction_date"] = tx_copy["transaction_date"].isoformat()
        serialized_tx.append(tx_copy)
    data["recent_transactions"] = serialized_tx
    return jsonify(data)
