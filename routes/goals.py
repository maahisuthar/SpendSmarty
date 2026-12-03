from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import parse_amount, parse_date

goals_bp = Blueprint("goals", __name__, url_prefix="/goals")


@goals_bp.route("/")
@login_required
def index():
    """List all savings goals with progress metrics."""
    user_id = session["user_id"]
    today = date.today()

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, goal_name, target_amount, current_amount, target_date, created_at
            FROM savings_goals
            WHERE user_id = %s
            ORDER BY target_date ASC, id DESC
            """,
            (user_id,),
        )
        rows = cursor.fetchall()

    goals = []
    total_target = 0.0
    total_saved = 0.0
    completed_count = 0

    for r in rows:
        target = float(r["target_amount"])
        current = float(r["current_amount"])
        remaining = max(target - current, 0.0)
        pct = round((current / target) * 100, 1) if target > 0 else 0.0
        days_left = (r["target_date"] - today).days
        is_completed = current >= target
        if is_completed:
            completed_count += 1
        total_target += target
        total_saved += current

        goals.append(
            {
                "id": r["id"],
                "goal_name": r["goal_name"],
                "target_amount": target,
                "current_amount": current,
                "remaining": remaining,
                "percentage": pct,
                "bar_width": min(pct, 100.0),
                "target_date": r["target_date"],
                "days_left": days_left,
                "is_completed": is_completed,
            }
        )

    return render_template(
        "goals.html",
        goals=goals,
        today=today.isoformat(),
        summary={
            "total_goals": len(goals),
            "completed_count": completed_count,
            "total_target": total_target,
            "total_saved": total_saved,
        },
    )


@goals_bp.route("/add", methods=["POST"])
@login_required
def add():
    """Create a new savings goal."""
    user_id = session["user_id"]
    goal_name = request.form.get("goal_name", "").strip()
    target_amount = parse_amount(request.form.get("target_amount"))
    current_amount = parse_amount(request.form.get("current_amount", "0"), allow_zero=True)
    target_date = parse_date(request.form.get("target_date"))

    if not goal_name or len(goal_name) > 150:
        flash("Please enter a valid goal name.", "danger")
        return redirect(url_for("goals.index"))

    if target_amount is None:
        flash("Target amount must be greater than 0.", "danger")
        return redirect(url_for("goals.index"))

    if current_amount is None:
        flash("Current saved amount must be 0 or greater.", "danger")
        return redirect(url_for("goals.index"))

    if target_date is None:
        flash("Please enter a valid target date.", "danger")
        return redirect(url_for("goals.index"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO savings_goals (user_id, goal_name, target_amount, current_amount, target_date)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (user_id, goal_name, str(target_amount), str(current_amount), target_date.isoformat()),
        )
    db.commit()
    flash(f"Savings goal '{goal_name}' created!", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/edit/<int:goal_id>", methods=["POST"])
@login_required
def edit(goal_id):
    """Edit an existing savings goal."""
    user_id = session["user_id"]
    goal_name = request.form.get("goal_name", "").strip()
    target_amount = parse_amount(request.form.get("target_amount"))
    current_amount = parse_amount(request.form.get("current_amount", "0"), allow_zero=True)
    target_date = parse_date(request.form.get("target_date"))

    if not goal_name or target_amount is None or current_amount is None or target_date is None:
        flash("Please enter valid details for the savings goal.", "danger")
        return redirect(url_for("goals.index"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            UPDATE savings_goals
            SET goal_name = %s, target_amount = %s, current_amount = %s, target_date = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                goal_name,
                str(target_amount),
                str(current_amount),
                target_date.isoformat(),
                goal_id,
                user_id,
            ),
        )
        updated = cursor.rowcount
    db.commit()

    if updated:
        flash(f"Savings goal '{goal_name}' updated.", "success")
    else:
        flash("Savings goal not found or access denied.", "danger")
    return redirect(url_for("goals.index"))


@goals_bp.route("/contribute/<int:goal_id>", methods=["POST"])
@login_required
def contribute(goal_id):
    """Add funds to a savings goal's current saved amount."""
    user_id = session["user_id"]
    contribution = parse_amount(request.form.get("amount"))
    if contribution is None:
        flash("Contribution amount must be greater than 0.", "danger")
        return redirect(url_for("goals.index"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            UPDATE savings_goals
            SET current_amount = current_amount + %s
            WHERE id = %s AND user_id = %s
            """,
            (str(contribution), goal_id, user_id),
        )
        updated = cursor.rowcount
    db.commit()

    if updated:
        flash("Savings goal progress updated!", "success")
    else:
        flash("Savings goal not found or access denied.", "danger")
    return redirect(url_for("goals.index"))


@goals_bp.route("/delete/<int:goal_id>", methods=["POST"])
@login_required
def delete(goal_id):
    """Delete a savings goal owned by the current user."""
    user_id = session["user_id"]
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "DELETE FROM savings_goals WHERE id = %s AND user_id = %s",
            (goal_id, user_id),
        )
        deleted = cursor.rowcount
    db.commit()

    if deleted:
        flash("Savings goal deleted.", "success")
    else:
        flash("Savings goal not found or access denied.", "danger")
    return redirect(url_for("goals.index"))
