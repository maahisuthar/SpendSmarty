"""Optional demo data seeder for SpendSmart BCA project demonstration."""
import os
import sys
from datetime import date, timedelta
from werkzeug.security import generate_password_hash

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app
from database.db import get_db


def seed_demo_user():
    app = create_app()
    with app.app_context():
        db = get_db()
        with db.cursor() as cursor:
            cursor.execute("SELECT id FROM users WHERE email = %s", ("demo@spendsmart.app",))
            existing = cursor.fetchone()
            if existing:
                print("Demo user 'demo@spendsmart.app' already exists (password: demo123).")
                return

            cursor.execute(
                """
                INSERT INTO users (full_name, email, password_hash, currency, theme_preference)
                VALUES (%s, %s, %s, 'INR', 'light')
                RETURNING id
                """,
                ("Aarav Mehta", "demo@spendsmart.app", generate_password_hash("demo123")),
            )
            user_id = cursor.fetchone()["id"]

            cursor.execute("SELECT id, name, type FROM categories WHERE user_id IS NULL")
            cats = {(r["name"], r["type"]): r["id"] for r in cursor.fetchall()}

            today = date.today()
            first_this_month = today.replace(day=1)
            prev_month = (first_this_month - timedelta(days=1)).replace(day=1)

            sample_tx = [
                # Previous month
                ("Monthly Salary", 60000, "income", cats[("Salary", "income")], prev_month + timedelta(days=1), "Bank Transfer", "November salary"),
                ("Apartment Rent", 14000, "expense", cats[("Rent", "expense")], prev_month + timedelta(days=3), "Net Banking", "Monthly rent"),
                ("Grocery & Dining", 5200, "expense", cats[("Food", "expense")], prev_month + timedelta(days=9), "UPI", "Groceries and snacks"),
                ("College Textbooks", 2800, "expense", cats[("Education", "expense")], prev_month + timedelta(days=14), "Debit Card", "Final year project reference books"),
                # Current month
                ("Monthly Salary", 65000, "income", cats[("Salary", "income")], first_this_month, "Bank Transfer", "Monthly salary credit"),
                ("Web Design Freelance", 12500, "income", cats[("Freelancing", "income")], min(today, first_this_month + timedelta(days=2)), "UPI", "Landing page project"),
                ("Apartment Rent", 14000, "expense", cats[("Rent", "expense")], first_this_month, "Net Banking", "Monthly apartment rent"),
                ("Supermarket Groceries", 4350, "expense", cats[("Food", "expense")], min(today, first_this_month + timedelta(days=1)), "UPI", "Fresh produce & staples"),
                ("Metro & Cab Commute", 1650, "expense", cats[("Transportation", "expense")], min(today, first_this_month + timedelta(days=1)), "UPI", "Daily travel pass"),
                ("Electricity & Wi-Fi", 2400, "expense", cats[("Bills", "expense")], today, "Net Banking", "Monthly utility bills"),
                ("Online Shopping", 3900, "expense", cats[("Shopping", "expense")], today, "Credit Card", "Headphones & accessories"),
            ]

            for title, amt, tx_type, cat_id, tx_date, method, desc in sample_tx:
                cursor.execute(
                    """
                    INSERT INTO transactions
                        (user_id, category_id, title, amount, type, transaction_date, payment_method, description)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, cat_id, title, amt, tx_type, tx_date.isoformat(), method, desc),
                )

            ym = today.strftime("%Y-%m")
            cursor.execute(
                "INSERT INTO budgets (user_id, category_id, is_overall, month_year, amount) VALUES (%s, NULL, TRUE, %s, %s)",
                (user_id, ym, 35000),
            )
            cursor.execute(
                "INSERT INTO budgets (user_id, category_id, is_overall, month_year, amount) VALUES (%s, %s, FALSE, %s, %s)",
                (user_id, cats[("Food", "expense")], ym, 5000),
            )
            cursor.execute(
                "INSERT INTO budgets (user_id, category_id, is_overall, month_year, amount) VALUES (%s, %s, FALSE, %s, %s)",
                (user_id, cats[("Shopping", "expense")], ym, 3500),
            )

            cursor.execute(
                """
                INSERT INTO savings_goals (user_id, goal_name, target_amount, current_amount, target_date)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, "New Laptop for Development", 20000, 14500, (today + timedelta(days=90)).isoformat()),
            )
            cursor.execute(
                """
                INSERT INTO savings_goals (user_id, goal_name, target_amount, current_amount, target_date)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, "Emergency Fund", 50000, 22000, (today + timedelta(days=180)).isoformat()),
            )

        db.commit()
        print("Seeded demo account: demo@spendsmart.app / demo123")


if __name__ == "__main__":
    seed_demo_user()
