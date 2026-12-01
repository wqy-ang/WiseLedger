-- WiseLedger database initialization for MySQL 8.0.16+ and 8.4.
CREATE DATABASE IF NOT EXISTS wiseledger
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE wiseledger;

CREATE TABLE IF NOT EXISTS users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS categories (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL,
    kind ENUM('income', 'expense') NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_categories_kind_name (kind, name),
    UNIQUE KEY uq_categories_id_kind (id, kind)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS transactions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    category_id BIGINT UNSIGNED NOT NULL,
    kind ENUM('income', 'expense') NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    occurred_on DATE NOT NULL,
    note VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_transactions_user_date (user_id, occurred_on),
    KEY ix_transactions_category_kind (category_id, kind),
    CONSTRAINT fk_transactions_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT fk_transactions_category_kind
        FOREIGN KEY (category_id, kind) REFERENCES categories (id, kind),
    CONSTRAINT chk_transactions_positive CHECK (amount > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS budgets (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    budget_month DATE NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    alert_percent DECIMAL(5, 2) NOT NULL DEFAULT 80.00,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_budgets_user_month (user_id, budget_month),
    CONSTRAINT fk_budgets_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT chk_budgets_month_start CHECK (EXTRACT(DAY FROM budget_month) = 1),
    CONSTRAINT chk_budgets_positive CHECK (amount > 0),
    CONSTRAINT chk_budgets_alert_percent CHECK (alert_percent BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO categories (name, kind) VALUES
    ('生活费', 'income'),
    ('兼职', 'income'),
    ('奖学金', 'income'),
    ('其他收入', 'income'),
    ('餐饮', 'expense'),
    ('交通', 'expense'),
    ('学习', 'expense'),
    ('购物', 'expense'),
    ('娱乐', 'expense'),
    ('其他支出', 'expense')
ON DUPLICATE KEY UPDATE name = categories.name;

-- Show import verification in the same authenticated connection.
SELECT DATABASE() AS active_database, VERSION() AS mysql_version;
SELECT TABLE_NAME, ENGINE FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('users', 'categories', 'transactions', 'budgets')
ORDER BY TABLE_NAME;
SELECT kind, COUNT(*) AS category_count FROM categories GROUP BY kind ORDER BY kind;
