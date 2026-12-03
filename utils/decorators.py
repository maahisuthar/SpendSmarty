from functools import wraps
from flask import session, redirect, url_for, flash, request, jsonify


def login_required(view):
    """Protect routes so only authenticated users can access them."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/") or request.is_json:
                return jsonify({"error": "Authentication required."}), 401
            flash("Please sign in to access your SpendSmart account.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped_view
