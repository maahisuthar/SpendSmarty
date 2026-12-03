import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash

from database.db import get_db
from utils.helpers import is_valid_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def landing():
    """Public landing / welcome page."""
    return render_template("landing.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new SpendSmart user account."""
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))

    form_data = {"full_name": "", "email": ""}
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        form_data = {"full_name": full_name, "email": email}

        if not full_name or len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("register.html", form_data=form_data)

        if not is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data=form_data)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form_data=form_data)

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("An account with this email already exists. Please log in.", "danger")
                return render_template("register.html", form_data=form_data)

            password_hash = generate_password_hash(password)
            cursor.execute(
                """
                INSERT INTO users (full_name, email, password_hash, currency, theme_preference)
                VALUES (%s, %s, %s, 'INR', 'light')
                RETURNING id
                """,
                (full_name, email, password_hash),
            )
            user_id = cursor.fetchone()["id"]
        db.commit()

        session.clear()
        session.permanent = True
        session["user_id"] = user_id
        session["user_name"] = full_name
        session["currency"] = "INR"
        session["theme"] = "light"

        flash(f"Welcome to SpendSmart, {full_name}! Your account has been created.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("register.html", form_data=form_data)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user."""
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))

    email_value = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        email_value = email

        if not is_valid_email(email) or not password:
            flash("Please enter both a valid email address and your password.", "danger")
            return render_template("login.html", email=email_value)

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, full_name, email, password_hash, currency, theme_preference
                FROM users
                WHERE email = %s
                """,
                (email,),
            )
            user = cursor.fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", email=email_value)

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["currency"] = user["currency"]
        session["theme"] = user["theme_preference"]

        next_url = request.args.get("next", "")
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)

        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("login.html", email=email_value)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Initiate password reset flow with a time-limited token."""
    reset_url = None
    submitted_email = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        submitted_email = email

        if not is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template(
                "forgot_password.html", reset_url=reset_url, email=submitted_email
            )

        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("SELECT id, full_name FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()

            if user:
                token = secrets.token_urlsafe(32)
                expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
                cursor.execute(
                    """
                    UPDATE users
                    SET reset_token = %s, reset_token_expires = %s
                    WHERE id = %s
                    """,
                    (token, expires_at, user["id"]),
                )
                db.commit()
                reset_url = url_for("auth.reset_password", token=token, _external=False)
                flash(
                    "Password reset instructions have been generated. Use the secure link below to reset your password.",
                    "success",
                )
            else:
                # Avoid leaking account existence while guiding demo users clearly
                flash(
                    "If an account matches that email, password reset instructions have been prepared.",
                    "info",
                )

    return render_template(
        "forgot_password.html", reset_url=reset_url, email=submitted_email
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Complete password reset using a valid token."""
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, full_name, reset_token_expires
            FROM users
            WHERE reset_token = %s
            """,
            (token,),
        )
        user = cursor.fetchone()

    expires_at = user["reset_token_expires"] if user else None
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if not user or not expires_at or expires_at < datetime.now(timezone.utc):
        flash("This password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 6:
            flash("New password must be at least 6 characters long.", "danger")
            return render_template("reset_password.html", token=token)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token)

        new_hash = generate_password_hash(password)
        with db.cursor() as cursor:
            cursor.execute(
                """
                UPDATE users
                SET password_hash = %s, reset_token = NULL, reset_token_expires = NULL
                WHERE id = %s
                """,
                (new_hash, user["id"]),
            )
        db.commit()

        flash("Your password has been updated. You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", token=token)


@auth_bp.route("/logout")
def logout():
    """Clear user session and log out."""
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
