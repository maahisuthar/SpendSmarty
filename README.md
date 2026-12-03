# SpendSmart – Personal Expense Tracker

**SpendSmart** is a full-stack personal finance management web application built with **Python Flask**, **Supabase (PostgreSQL)**, **Bootstrap 5**, **Chart.js**, and **Lucide Icons**. Designed as a clean, modern SaaS dashboard, it helps users track income, expenses, monthly budgets, savings goals, and financial analytics.

---

## Key Features

- **User Authentication & Security**: Registration, Login, Forgot/Reset Password flow, Logout, session-based access control, and salted password hashing (`Werkzeug`).
- **Interactive Dashboard**: Real-time Total Balance, Monthly Income, Monthly Expenses, Monthly Savings & Savings Rate, Income vs Expenses chart, Daily Spending Trend, Category Expense Distribution, Budget Usage Summary, Recent Transactions, Recent Activity, Month Selector, and Quick Add Transaction modal.
- **Transaction Management**: Add, edit, and delete Income/Expense entries with dynamic category filtering, payment methods, search, and multi-criteria filtering (date range, category, type).
- **Budget Management**: Set overall monthly budgets and category-wise limits with live progress bars, 80% warning alerts, and 100% overspend alerts.
- **Reports & Analytics**: Date-range filtering with quick presets, monthly comparison charts, category-wise expense breakdown, and one-click **CSV Export**.
- **Savings Goals**: Create financial targets (e.g., saving ₹20,000 for a new laptop), add quick contributions, edit or delete goals, and monitor progress bars.
- **Profile & Settings**: Update name and email, change password, select preferred currency (`INR ₹`, `USD $`, `EUR €`, `GBP £`, `JPY ¥`), and toggle **Light / Dark Mode**.

---

## Project Structure

```
spendsmart/
├── app.py                  # Flask application factory & entry point
├── config.py               # Environment & PostgreSQL/Supabase configuration
├── requirements.txt        # Python package dependencies
├── .env.example            # Environment variable template
├── README.md               # Project documentation & setup guide
├── database/
│   ├── __init__.py
│   ├── db.py               # PostgreSQL connection helper & auto schema initializer
│   └── schema.sql          # Standalone PostgreSQL/Supabase DDL script
├── routes/
│   ├── __init__.py
│   ├── auth.py             # Landing, Register, Login, Forgot/Reset Password, Logout
│   ├── dashboard.py        # Main Dashboard & /api/dashboard-data
│   ├── transactions.py     # Transactions CRUD, search & filters
│   ├── budgets.py          # Monthly & category budgets + alert thresholds
│   ├── reports.py          # Financial analytics & CSV export
│   ├── goals.py            # Savings goals CRUD & contributions
│   └── settings.py         # Profile, password, currency & theme settings
├── utils/
│   ├── __init__.py
│   ├── decorators.py       # @login_required route guard
│   ├── helpers.py          # Currency formatting, validation & date helpers
│   └── seed.py             # Optional demo data seeder script
├── static/
│   ├── css/style.css       # Custom fintech SaaS styles (Light & Dark themes)
│   ├── js/                 # Chart.js & modal interaction scripts
│   └── images/             # Brand SVG logo & favicon
├── templates/              # Jinja2 HTML templates
└── tests/
    └── test_app.py         # Automated PostgreSQL end-to-end test suite
```

---

## Setup & Installation Guide

### 1. Prerequisites

- **Python 3.10+**
- **Supabase project (PostgreSQL 15+)** or any PostgreSQL database

### 2. Create & Activate a Virtual Environment

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\spendsmart
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure Supabase & Environment Variables

1. In your Supabase project dashboard, open **Connect → Transaction pooler** (port `6543`, recommended for Vercel serverless).
2. Copy `.env.example` to `.env` and set `DATABASE_URL` and `SECRET_KEY`:

```env
SECRET_KEY=your-secure-random-key
DATABASE_URL=postgresql://postgres.<project-ref>:[YOUR-PASSWORD]@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
```

3. *(Optional)* You can manually run `database/schema.sql` in the Supabase SQL Editor — or simply start the Flask app, which automatically creates all 5 tables (`users`, `categories`, `transactions`, `budgets`, `savings_goals`) and default categories if they do not exist.

### 5. Run the Application

```powershell
python app.py
```

Open your browser and visit: **http://127.0.0.1:5000**

### 6. *(Optional)* Load Demo Data

To populate a ready-to-demonstrate account (`demo@spendsmart.app` / `demo123`):

```powershell
python utils/seed.py
```

### 7. Run Automated Tests

Set `TEST_DATABASE_URL` to a dedicated test PostgreSQL database, then run:

```powershell
python tests/test_app.py
```
