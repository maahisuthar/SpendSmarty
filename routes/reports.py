import csv
import io
from datetime import date
from flask import Blueprint, render_template, request, session, Response

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import parse_date, month_bounds, current_month_str

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def _resolve_date_range():
    """Return validated (start_date_str, end_date_str) defaulting to current month."""
    default_start, default_end = month_bounds(current_month_str())
    raw_start = parse_date(request.args.get("start_date"))
    raw_end = parse_date(request.args.get("end_date"))
    start_str = raw_start.isoformat() if raw_start else default_start
    end_str = raw_end.isoformat() if raw_end else default_end
    if start_str > end_str:
        start_str, end_str = end_str, start_str
    return start_str, end_str


@reports_bp.route("/")
@login_required
def index():
    """Render comprehensive Reports and Analytics page."""
    user_id = session["user_id"]
    start_str, end_str = _resolve_date_range()

    db = get_db()
    with db.cursor() as cursor:
        # 1. Overall summary in date range
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS total_expense,
                COUNT(*) AS tx_count
            FROM transactions
            WHERE user_id = %s AND transaction_date BETWEEN %s AND %s
            """,
            (user_id, start_str, end_str),
        )
        totals_row = cursor.fetchone()
        total_income = float(totals_row["total_income"])
        total_expense = float(totals_row["total_expense"])
        net_savings = total_income - total_expense
        savings_rate = round((net_savings / total_income) * 100, 1) if total_income > 0 else 0.0

        # 2. Monthly comparison breakdown within date range
        cursor.execute(
            """
            SELECT
                DATE_FORMAT(transaction_date, '%%Y-%%m') AS ym,
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS expense
            FROM transactions
            WHERE user_id = %s AND transaction_date BETWEEN %s AND %s
            GROUP BY ym
            ORDER BY ym ASC
            """,
            (user_id, start_str, end_str),
        )
        monthly_rows = cursor.fetchall()

        monthly_breakdown = []
        for r in monthly_rows:
            y, m = map(int, r["ym"].split("-"))
            inc = float(r["income"])
            exp = float(r["expense"])
            sav = inc - exp
            rate = round((sav / inc) * 100, 1) if inc > 0 else 0.0
            monthly_breakdown.append(
                {
                    "ym": r["ym"],
                    "label": date(y, m, 1).strftime("%b %Y"),
                    "income": inc,
                    "expense": exp,
                    "savings": sav,
                    "savings_rate": rate,
                }
            )

        # 3. Category-wise expense analysis
        cursor.execute(
            """
            SELECT c.name, c.color,
                   COUNT(t.id) AS tx_count,
                   COALESCE(SUM(t.amount), 0) AS total_amount
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = %s
              AND t.type = 'expense'
              AND t.transaction_date BETWEEN %s AND %s
            GROUP BY c.id, c.name, c.color
            ORDER BY total_amount DESC
            """,
            (user_id, start_str, end_str),
        )
        cat_rows = cursor.fetchall()
        category_analysis = []
        for r in cat_rows:
            amt = float(r["total_amount"])
            share = round((amt / total_expense) * 100, 1) if total_expense > 0 else 0.0
            category_analysis.append(
                {
                    "name": r["name"],
                    "color": r["color"],
                    "tx_count": r["tx_count"],
                    "amount": amt,
                    "share": share,
                }
            )

        # 4. Income source breakdown
        cursor.execute(
            """
            SELECT c.name, c.color,
                   COUNT(t.id) AS tx_count,
                   COALESCE(SUM(t.amount), 0) AS total_amount
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.user_id = %s
              AND t.type = 'income'
              AND t.transaction_date BETWEEN %s AND %s
            GROUP BY c.id, c.name, c.color
            ORDER BY total_amount DESC
            """,
            (user_id, start_str, end_str),
        )
        income_rows = cursor.fetchall()
        income_analysis = [
            {
                "name": r["name"],
                "color": r["color"],
                "tx_count": r["tx_count"],
                "amount": float(r["total_amount"]),
                "share": round((float(r["total_amount"]) / total_income) * 100, 1)
                if total_income > 0
                else 0.0,
            }
            for r in income_rows
        ]

    charts_data = {
        "monthly_labels": [m["label"] for m in monthly_breakdown],
        "monthly_income": [m["income"] for m in monthly_breakdown],
        "monthly_expense": [m["expense"] for m in monthly_breakdown],
        "monthly_savings": [m["savings"] for m in monthly_breakdown],
        "category_labels": [c["name"] for c in category_analysis],
        "category_amounts": [c["amount"] for c in category_analysis],
        "category_colors": [c["color"] for c in category_analysis],
    }

    return render_template(
        "reports.html",
        start_date=start_str,
        end_date=end_str,
        summary={
            "total_income": total_income,
            "total_expense": total_expense,
            "net_savings": net_savings,
            "savings_rate": savings_rate,
            "tx_count": totals_row["tx_count"],
        },
        monthly_breakdown=monthly_breakdown,
        category_analysis=category_analysis,
        income_analysis=income_analysis,
        charts_data=charts_data,
    )


@reports_bp.route("/export-csv")
@login_required
def export_csv():
    """Export filtered user transactions as a downloadable CSV report."""
    user_id = session["user_id"]
    start_str, end_str = _resolve_date_range()
    tx_type = request.args.get("type", "").strip()

    db = get_db()
    query = """
        SELECT t.transaction_date, t.title, t.type, c.name AS category_name,
               t.amount, t.payment_method, t.description
        FROM transactions t
        JOIN categories c ON t.category_id = c.id
        WHERE t.user_id = %s AND t.transaction_date BETWEEN %s AND %s
    """
    params = [user_id, start_str, end_str]
    if tx_type in ("income", "expense"):
        query += " AND t.type = %s"
        params.append(tx_type)
    query += " ORDER BY t.transaction_date DESC, t.id DESC"

    with db.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Date", "Title", "Type", "Category", "Amount", "Payment Method", "Description"]
    )
    for r in rows:
        writer.writerow(
            [
                r["transaction_date"].isoformat(),
                r["title"],
                r["type"].capitalize(),
                r["category_name"],
                f"{float(r['amount']):.2f}",
                r["payment_method"],
                r["description"] or "",
            ]
        )

    filename = f"spendsmart_report_{start_str}_to_{end_str}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
