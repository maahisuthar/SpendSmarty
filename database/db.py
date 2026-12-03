import psycopg
from psycopg.rows import dict_row
from flask import current_app, g


DEFAULT_CATEGORIES = [
    # Expense categories
    ("Food", "expense", "utensils", "#F97316"),
    ("Shopping", "expense", "shopping-bag", "#EC4899"),
    ("Transportation", "expense", "car", "#3B82F6"),
    ("Education", "expense", "graduation-cap", "#8B5CF6"),
    ("Entertainment", "expense", "film", "#A855F7"),
    ("Healthcare", "expense", "heart-pulse", "#EF4444"),
    ("Bills", "expense", "receipt", "#EAB308"),
    ("Rent", "expense", "home", "#6366F1"),
    ("Travel", "expense", "plane", "#06B6D4"),
    ("Other", "expense", "more-horizontal", "#64748B"),
    # Income categories
    ("Salary", "income", "briefcase", "#10B981"),
    ("Freelancing", "income", "laptop", "#059669"),
    ("Business", "income", "building-2", "#14B8A6"),
    ("Gifts", "income", "gift", "#22C55E"),
    ("Other", "income", "plus-circle", "#64748B"),
]


def _connect():
    """Open a PostgreSQL (Supabase) connection configured for pooled serverless use."""
    db_url = current_app.config.get("DATABASE_URL")
    # prepare_threshold=None is required for Supavisor transaction pooling (port 6543).
    common_kwargs = {
        "row_factory": dict_row,
        "prepare_threshold": None,
        "connect_timeout": 10,
        "autocommit": False,
    }
    if db_url:
        if "sslmode=" not in db_url and "127.0.0.1" not in db_url and "localhost" not in db_url:
            common_kwargs["sslmode"] = "require"
        return psycopg.connect(db_url, **common_kwargs)

    host = current_app.config.get("PGHOST")
    if not host:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL to your Supabase PostgreSQL URI."
        )

    return psycopg.connect(
        host=host,
        port=current_app.config["PGPORT"],
        user=current_app.config["PGUSER"],
        password=current_app.config["PGPASSWORD"],
        dbname=current_app.config["PGDATABASE"],
        sslmode=current_app.config.get("PGSSLMODE", "require"),
        **common_kwargs,
    )


def get_db():
    """Get a request-scoped PostgreSQL connection."""
    if "db" not in g:
        g.db = _connect()
    return g.db


def close_db(e=None):
    """Close the request-scoped PostgreSQL connection if opened."""
    db = g.pop("db", None)
    if db is not None and not db.closed:
        db.close()


def init_db(force=False):
    """Create tables, indexes, RLS, and default categories if they do not exist."""
    conn = _connect()
    try:
        with conn.cursor() as cursor:
            if not force:
                cursor.execute("SELECT to_regclass('public.users') AS tbl")
                row = cursor.fetchone()
                if row and row["tbl"]:
                    return

            cursor.execute(
                """
                CREATE OR REPLACE FUNCTION public.set_updated_at()
                RETURNS TRIGGER
                LANGUAGE plpgsql
                SECURITY INVOKER
                SET search_path = ''
                AS $$
                BEGIN
                    NEW.updated_at = now();
                    RETURN NEW;
                END;
                $$;
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.users (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    theme_preference TEXT NOT NULL DEFAULT 'light'
                        CHECK (theme_preference IN ('light', 'dark')),
                    reset_token TEXT NULL,
                    reset_token_expires TIMESTAMPTZ NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS idx_users_reset_token
                    ON public.users (reset_token) WHERE reset_token IS NOT NULL;
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.categories (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    user_id BIGINT NULL REFERENCES public.users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    icon TEXT NOT NULL DEFAULT 'tag',
                    color TEXT NOT NULL DEFAULT '#10B981',
                    is_default BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS idx_categories_user_type
                    ON public.categories (user_id, type);
                CREATE UNIQUE INDEX IF NOT EXISTS uq_default_categories_name_type
                    ON public.categories (name, type) WHERE user_id IS NULL;
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.transactions (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
                    category_id BIGINT NOT NULL REFERENCES public.categories(id) ON DELETE RESTRICT,
                    title TEXT NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                    transaction_date DATE NOT NULL,
                    payment_method TEXT NOT NULL DEFAULT 'UPI',
                    description TEXT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS idx_transactions_user_date
                    ON public.transactions (user_id, transaction_date);
                CREATE INDEX IF NOT EXISTS idx_transactions_user_type
                    ON public.transactions (user_id, type);
                CREATE INDEX IF NOT EXISTS idx_transactions_category_id
                    ON public.transactions (category_id);
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.budgets (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
                    category_id BIGINT NULL REFERENCES public.categories(id) ON DELETE CASCADE,
                    is_overall BOOLEAN NOT NULL DEFAULT FALSE,
                    month_year CHAR(7) NOT NULL,
                    amount NUMERIC(12, 2) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS idx_budgets_user_month
                    ON public.budgets (user_id, month_year);
                CREATE INDEX IF NOT EXISTS idx_budgets_category_id
                    ON public.budgets (category_id);
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS public.savings_goals (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
                    goal_name TEXT NOT NULL,
                    target_amount NUMERIC(12, 2) NOT NULL,
                    current_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
                    target_date DATE NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS idx_goals_user
                    ON public.savings_goals (user_id, target_date);
                """
            )

            for tbl in ("users", "transactions", "budgets", "savings_goals"):
                cursor.execute(
                    f"""
                    DROP TRIGGER IF EXISTS trg_{tbl}_updated_at ON public.{tbl};
                    CREATE TRIGGER trg_{tbl}_updated_at
                        BEFORE UPDATE ON public.{tbl}
                        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
                    """
                )

            for tbl in ("users", "categories", "transactions", "budgets", "savings_goals"):
                cursor.execute(
                    f"""
                    ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;
                    REVOKE ALL ON TABLE public.{tbl} FROM anon, authenticated;
                    """
                )

            for name, cat_type, icon, color in DEFAULT_CATEGORIES:
                cursor.execute(
                    """
                    INSERT INTO public.categories (user_id, name, type, icon, color, is_default)
                    VALUES (NULL, %s, %s, %s, %s, TRUE)
                    ON CONFLICT (name, type) WHERE user_id IS NULL DO NOTHING
                    """,
                    (name, cat_type, icon, color),
                )
        conn.commit()
    finally:
        conn.close()
