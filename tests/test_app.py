import os
import sys
import unittest
from datetime import date

import psycopg

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


class SpendSmartEndToEndTests(unittest.TestCase):
    """End-to-end tests covering auth, CRUD, calculations, budgets, goals, reports, and isolation."""

    @classmethod
    def setUpClass(cls):
        if not TEST_DATABASE_URL:
            raise unittest.SkipTest(
                "Set TEST_DATABASE_URL to a dedicated test PostgreSQL database to run end-to-end tests."
            )
        cls.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE_URL": TEST_DATABASE_URL,
            }
        )

    def setUp(self):
        # Reset test database tables before each test method for clean isolation
        from database.db import init_db

        with self.app.app_context():
            init_db(force=True)

        with psycopg.connect(TEST_DATABASE_URL, prepare_threshold=None) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    TRUNCATE TABLE
                        public.transactions,
                        public.budgets,
                        public.savings_goals,
                        public.categories,
                        public.users
                    RESTART IDENTITY CASCADE
                    """
                )
            conn.commit()

        with self.app.app_context():
            init_db(force=True)

        self.client = self.app.test_client()

    def _register(self, name="Aarav Test", email="aarav@example.com", password="password123"):
        return self.client.post(
            "/register",
            data={
                "full_name": name,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )

    def _get_category_id(self, name, cat_type):
        from database.db import get_db

        with self.app.app_context():
            db = get_db()
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM categories WHERE name = %s AND type = %s LIMIT 1",
                    (name, cat_type),
                )
                row = cursor.fetchone()
                return row["id"]

    def test_01_public_routes_and_auth_protection(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"SpendSmart", res.data)

        # Protected route redirects to login when unauthenticated
        res = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.headers["Location"])

    def test_02_register_login_logout_and_password_reset(self):
        res = self._register()
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Welcome to SpendSmart, Aarav Test!", res.data)

        # Logout
        res = self.client.get("/logout", follow_redirects=True)
        self.assertIn(b"signed out", res.data)

        # Invalid login
        res = self.client.post(
            "/login",
            data={"email": "aarav@example.com", "password": "wrong"},
            follow_redirects=True,
        )
        self.assertIn(b"Invalid email or password", res.data)

        # Valid login
        res = self.client.post(
            "/login",
            data={"email": "aarav@example.com", "password": "password123"},
            follow_redirects=True,
        )
        self.assertIn(b"Welcome back, Aarav Test!", res.data)

        # Forgot & reset password flow
        self.client.get("/logout")
        res = self.client.post(
            "/forgot-password",
            data={"email": "aarav@example.com"},
            follow_redirects=True,
        )
        self.assertIn(b"/reset-password/", res.data)

        # Extract token from DB and submit new password
        from database.db import get_db

        with self.app.app_context():
            db = get_db()
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT reset_token FROM users WHERE email = %s",
                    ("aarav@example.com",),
                )
                token = cursor.fetchone()["reset_token"]
        self.assertIsNotNone(token)

        res = self.client.post(
            f"/reset-password/{token}",
            data={"password": "newpass456", "confirm_password": "newpass456"},
            follow_redirects=True,
        )
        self.assertIn(b"Your password has been updated", res.data)

        res = self.client.post(
            "/login",
            data={"email": "aarav@example.com", "password": "newpass456"},
            follow_redirects=True,
        )
        self.assertIn(b"Welcome back, Aarav Test!", res.data)

    def test_03_transactions_crud_filtering_and_dashboard_calculations(self):
        self._register()
        salary_id = self._get_category_id("Salary", "income")
        food_id = self._get_category_id("Food", "expense")
        today_str = date.today().isoformat()
        month_str = date.today().strftime("%Y-%m")

        # Add income 50000
        res = self.client.post(
            "/transactions/add",
            data={
                "title": "Monthly Salary",
                "amount": "50000.00",
                "type": "income",
                "category_id": salary_id,
                "transaction_date": today_str,
                "payment_method": "Bank Transfer",
                "description": "December salary",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Monthly Salary", res.data)

        # Add expense 4500
        res = self.client.post(
            "/transactions/add",
            data={
                "title": "Supermarket Groceries",
                "amount": "4500.00",
                "type": "expense",
                "category_id": food_id,
                "transaction_date": today_str,
                "payment_method": "UPI",
                "description": "Weekly groceries",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Supermarket Groceries", res.data)

        # Verify dashboard JSON calculations
        res = self.client.get(f"/api/dashboard-data?month={month_str}")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload["summary"]["total_income"], 50000.0)
        self.assertEqual(payload["summary"]["total_expenses"], 4500.0)
        self.assertEqual(payload["summary"]["monthly_savings"], 45500.0)
        self.assertEqual(payload["summary"]["total_balance"], 45500.0)
        self.assertEqual(payload["summary"]["savings_rate"], 91.0)

        # Edit the expense to 5000
        tx_id = payload["recent_transactions"][0]["id"]
        res = self.client.post(
            f"/transactions/edit/{tx_id}",
            data={
                "title": "Supermarket Groceries Updated",
                "amount": "5000.00",
                "type": "expense",
                "category_id": food_id,
                "transaction_date": today_str,
                "payment_method": "Debit Card",
                "description": "Updated",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Supermarket Groceries Updated", res.data)

        # Search filter check
        res = self.client.get("/transactions/?search=Groceries&type=expense")
        self.assertIn(b"Supermarket Groceries Updated", res.data)
        self.assertNotIn(b"Monthly Salary", res.data)

        # Delete the expense
        res = self.client.post(f"/transactions/delete/{tx_id}", follow_redirects=True)
        self.assertIn(b"Transaction deleted successfully", res.data)

        res = self.client.get(f"/api/dashboard-data?month={month_str}")
        payload = res.get_json()
        self.assertEqual(payload["summary"]["total_expenses"], 0.0)
        self.assertEqual(payload["summary"]["total_balance"], 50000.0)

    def test_04_budget_alerts_80_and_100_percent(self):
        self._register()
        food_id = self._get_category_id("Food", "expense")
        month_str = date.today().strftime("%Y-%m")
        today_str = date.today().isoformat()

        # Set overall budget 10000 and Food budget 2000
        self.client.post(
            "/budgets/save",
            data={"scope": "overall", "month_year": month_str, "amount": "10000"},
            follow_redirects=True,
        )
        self.client.post(
            "/budgets/save",
            data={
                "scope": "category",
                "month_year": month_str,
                "category_id": food_id,
                "amount": "2000",
            },
            follow_redirects=True,
        )

        # Spend 1700 on Food (85% of Food budget -> warning)
        self.client.post(
            "/transactions/add",
            data={
                "title": "Dinner Out",
                "amount": "1700.00",
                "type": "expense",
                "category_id": food_id,
                "transaction_date": today_str,
                "payment_method": "UPI",
            },
        )
        res = self.client.get(f"/budgets/?month={month_str}")
        self.assertIn(b"85.0%", res.data)
        self.assertIn(b"80%+ Warning", res.data)

        # Spend 500 more on Food (2200/2000 = 110% -> exceeded)
        self.client.post(
            "/transactions/add",
            data={
                "title": "Lunch",
                "amount": "500.00",
                "type": "expense",
                "category_id": food_id,
                "transaction_date": today_str,
                "payment_method": "Cash",
            },
        )
        res = self.client.get(f"/budgets/?month={month_str}")
        self.assertIn(b"Budget exceeded for Food", res.data)

    def test_05_savings_goals_reports_csv_and_user_isolation(self):
        self._register(name="User One", email="u1@example.com")
        food_id = self._get_category_id("Food", "expense")
        today_str = date.today().isoformat()

        # Create savings goal and contribute
        self.client.post(
            "/goals/add",
            data={
                "goal_name": "MacBook Pro Fund",
                "target_amount": "20000",
                "current_amount": "5000",
                "target_date": "2027-06-01",
            },
            follow_redirects=True,
        )
        res = self.client.get("/goals/")
        self.assertIn(b"MacBook Pro Fund", res.data)
        self.assertIn(b"25.0%", res.data)

        from database.db import get_db

        with self.app.app_context():
            db = get_db()
            with db.cursor() as cursor:
                cursor.execute("SELECT id FROM savings_goals LIMIT 1")
                goal_id = cursor.fetchone()["id"]

        self.client.post(
            f"/goals/contribute/{goal_id}",
            data={"amount": "5000"},
            follow_redirects=True,
        )
        res = self.client.get("/goals/")
        self.assertIn(b"50.0%", res.data)

        # Edit goal
        self.client.post(
            f"/goals/edit/{goal_id}",
            data={
                "goal_name": "MacBook Pro Updated",
                "target_amount": "25000",
                "current_amount": "10000",
                "target_date": "2027-07-01",
            },
            follow_redirects=True,
        )
        res = self.client.get("/goals/")
        self.assertIn(b"MacBook Pro Updated", res.data)
        self.assertIn(b"40.0%", res.data)

        # Add transaction, check Reports page, and export CSV
        self.client.post(
            "/transactions/add",
            data={
                "title": "User One Coffee",
                "amount": "250.00",
                "type": "expense",
                "category_id": food_id,
                "transaction_date": today_str,
                "payment_method": "UPI",
            },
        )
        res = self.client.get(f"/reports/?start_date={today_str}&end_date={today_str}")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"250.00", res.data)

        res = self.client.get(f"/reports/export-csv?start_date={today_str}&end_date={today_str}")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.content_type)
        self.assertIn(b"User One Coffee", res.data)
        self.assertIn(b"250.00", res.data)

        # Update settings (profile, password, currency & dark mode)
        res = self.client.post(
            "/settings/profile",
            data={"full_name": "User One Edited", "email": "u1@example.com"},
            follow_redirects=True,
        )
        self.assertIn(b"User One Edited", res.data)

        res = self.client.post(
            "/settings/password",
            data={
                "current_password": "password123",
                "new_password": "updatedpass789",
                "confirm_password": "updatedpass789",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Password updated successfully", res.data)

        res = self.client.post(
            "/settings/preferences",
            data={"currency": "USD", "theme_preference": "dark"},
            follow_redirects=True,
        )
        self.assertIn(b'data-theme="dark"', res.data)
        self.assertIn(b"$250.00", self.client.get("/transactions/").data)

        # Register second user and confirm User One's data is completely isolated
        self.client.get("/logout")
        self._register(name="User Two", email="u2@example.com")
        self.assertNotIn(b"User One Coffee", self.client.get("/transactions/").data)
        self.assertNotIn(b"MacBook Pro Updated", self.client.get("/goals/").data)

        # User Two cannot delete User One's goal
        res = self.client.post(f"/goals/delete/{goal_id}", follow_redirects=True)
        self.assertIn(b"not found or access denied", res.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
