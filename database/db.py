import pymysql
from pymysql.cursors import DictCursor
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


def _connect_params(include_db=True):
    """Build PyMySQL connection kwargs from Flask app config."""
    params = {
        "host": current_app.config["MYSQL_HOST"],
        "port": current_app.config["MYSQL_PORT"],
        "user": current_app.config["MYSQL_USER"],
        "password": current_app.config["MYSQL_PASSWORD"],
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
    }
    if include_db:
        params["database"] = current_app.config["MYSQL_DATABASE"]
    return params


def get_db():
    """Get a request-scoped MySQL connection."""
    if "db" not in g:
        g.db = pymysql.connect(**_connect_params(include_db=True))
    return g.db


def close_db(e=None):
    """Close the request-scoped MySQL connection if opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create database, tables, and default categories if they do not exist."""
    db_name = current_app.config["MYSQL_DATABASE"]
    conn = pymysql.connect(**_connect_params(include_db=False))
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(191) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                    theme_preference ENUM('light', 'dark') NOT NULL DEFAULT 'light',
                    reset_token VARCHAR(128) NULL,
                    reset_token_expires DATETIME NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS categories (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NULL,
                    name VARCHAR(80) NOT NULL,
                    type ENUM('income', 'expense') NOT NULL,
                    icon VARCHAR(50) NOT NULL DEFAULT 'tag',
                    color VARCHAR(20) NOT NULL DEFAULT '#10B981',
                    is_default TINYINT(1) NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_categories_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE,
                    INDEX idx_categories_user_type (user_id, type)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    category_id INT NOT NULL,
                    title VARCHAR(150) NOT NULL,
                    amount DECIMAL(12, 2) NOT NULL,
                    type ENUM('income', 'expense') NOT NULL,
                    transaction_date DATE NOT NULL,
                    payment_method VARCHAR(50) NOT NULL DEFAULT 'UPI',
                    description TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    CONSTRAINT fk_transactions_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE,
                    CONSTRAINT fk_transactions_category
                        FOREIGN KEY (category_id) REFERENCES categories(id)
                        ON DELETE RESTRICT,
                    INDEX idx_transactions_user_date (user_id, transaction_date),
                    INDEX idx_transactions_user_type (user_id, type)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS budgets (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    category_id INT NULL,
                    is_overall TINYINT(1) NOT NULL DEFAULT 0,
                    month_year CHAR(7) NOT NULL,
                    amount DECIMAL(12, 2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    CONSTRAINT fk_budgets_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE,
                    CONSTRAINT fk_budgets_category
                        FOREIGN KEY (category_id) REFERENCES categories(id)
                        ON DELETE CASCADE,
                    INDEX idx_budgets_user_month (user_id, month_year)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS savings_goals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    goal_name VARCHAR(150) NOT NULL,
                    target_amount DECIMAL(12, 2) NOT NULL,
                    current_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
                    target_date DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    CONSTRAINT fk_goals_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE,
                    INDEX idx_goals_user (user_id, target_date)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            # Seed default categories if missing
            for name, cat_type, icon, color in DEFAULT_CATEGORIES:
                cursor.execute(
                    """
                    SELECT id FROM categories
                    WHERE user_id IS NULL AND name = %s AND type = %s
                    """,
                    (name, cat_type),
                )
                if not cursor.fetchone():
                    cursor.execute(
                        """
                        INSERT INTO categories (user_id, name, type, icon, color, is_default)
                        VALUES (NULL, %s, %s, %s, %s, 1)
                        """,
                        (name, cat_type, icon, color),
                    )
        conn.commit()
    finally:
        conn.close()
