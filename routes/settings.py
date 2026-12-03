from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash

from database.db import get_db
from utils.decorators import login_required
from utils.helpers import is_valid_email, CURRENCY_SYMBOLS

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


@settings_bp.route("/")
@login_required
def index():
    """Display user profile, account statistics, and preferences."""
    user_id = session["user_id"]
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, full_name, email, currency, theme_preference, created_at
            FROM users
            WHERE id = %s
            """,
            (user_id,),
        )
        user = cursor.fetchone()

        cursor.execute(
            "SELECT COUNT(*) AS tx_count FROM transactions WHERE user_id = %s",
            (user_id,),
        )
        tx_count = cursor.fetchone()["tx_count"]

        cursor.execute(
            "SELECT COUNT(*) AS goal_count FROM savings_goals WHERE user_id = %s",
            (user_id,),
        )
        goal_count = cursor.fetchone()["goal_count"]

    return render_template(
        "settings.html",
        user=user,
        currencies=CURRENCY_SYMBOLS,
        stats={"tx_count": tx_count, "goal_count": goal_count},
    )


@settings_bp.route("/profile", methods=["POST"])
@login_required
def update_profile():
    """Update user's full name and email address."""
    user_id = session["user_id"]
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()

    if not full_name or len(full_name) < 2:
        flash("Full name must be at least 2 characters.", "danger")
        return redirect(url_for("settings.index"))

    if not is_valid_email(email):
        flash("Please enter a valid email address.", "danger")
        return redirect(url_for("settings.index"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT id FROM users WHERE email = %s AND id != %s",
            (email, user_id),
        )
        if cursor.fetchone():
            flash("Another account is already using that email address.", "danger")
            return redirect(url_for("settings.index"))

        cursor.execute(
            """
            UPDATE users
            SET full_name = %s, email = %s
            WHERE id = %s
            """,
            (full_name, email, user_id),
        )
    db.commit()

    session["user_name"] = full_name
    flash("Profile information updated successfully.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/password", methods=["POST"])
@login_required
def change_password():
    """Change the logged-in user's password."""
    user_id = session["user_id"]
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if len(new_password) < 6:
        flash("New password must be at least 6 characters long.", "danger")
        return redirect(url_for("settings.index"))

    if new_password != confirm_password:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("settings.index"))

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT password_hash FROM users WHERE id = %s",
            (user_id,),
        )
        user = cursor.fetchone()
        if not user or not check_password_hash(user["password_hash"], current_password):
            flash("Current password is incorrect.", "danger")
            return redirect(url_for("settings.index"))

        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (generate_password_hash(new_password), user_id),
        )
    db.commit()

    flash("Password updated successfully.", "success")
    return redirect(url_for("settings.index"))


@settings_bp.route("/preferences", methods=["POST"])
@login_required
def update_preferences():
    """Update currency and Light/Dark theme preferences."""
    user_id = session["user_id"]
    currency = request.form.get("currency", "INR").strip().upper()
    theme = request.form.get("theme_preference", "light").strip().lower()

    if currency not in CURRENCY_SYMBOLS:
        currency = "INR"
    if theme not in ("light", "dark"):
        theme = "light"

    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            UPDATE users
            SET currency = %s, theme_preference = %s
            WHERE id = %s
            """,
            (currency, theme, user_id),
        )
    db.commit()

    session["currency"] = currency
    session["theme"] = theme
    flash("Preferences saved.", "success")
    return redirect(url_for("settings.index"))
