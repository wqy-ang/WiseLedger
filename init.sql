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
    theme ENUM('teal', 'blue', 'violet', 'amber') NOT NULL DEFAULT 'teal',
    is_deleted TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS user_avatars (
    user_id BIGINT UNSIGNED NOT NULL,
    image MEDIUMBLOB NOT NULL,
    PRIMARY KEY (user_id),
    CONSTRAINT fk_user_avatars_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS savings_goals (
    user_id BIGINT UNSIGNED NOT NULL,
    target_amount DECIMAL(12, 2) NOT NULL,
    saved_amount DECIMAL(12, 2) NOT NULL,
    deadline DATE NOT NULL,
    PRIMARY KEY (user_id),
    CONSTRAINT fk_savings_goals_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT chk_savings_goals_target CHECK (target_amount > 0),
    CONSTRAINT chk_savings_goals_saved CHECK (saved_amount >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS categories (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL,
    kind ENUM('income', 'expense') NOT NULL,
    user_id BIGINT UNSIGNED NULL,
    owner_key BIGINT UNSIGNED GENERATED ALWAYS AS (COALESCE(user_id, 0)) STORED,
    PRIMARY KEY (id),
    UNIQUE KEY uq_categories_owner_kind_name (owner_key, kind, name),
    UNIQUE KEY uq_categories_id_kind (id, kind),
    KEY ix_categories_user (user_id),
    CONSTRAINT fk_categories_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS transactions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    category_id BIGINT UNSIGNED NOT NULL,
    kind ENUM('income', 'expense') NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    occurred_on DATE NOT NULL,
    note VARCHAR(255) NULL,
    tags JSON NOT NULL DEFAULT (JSON_ARRAY()),
    is_deleted TINYINT(1) NOT NULL DEFAULT 0,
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

CREATE TABLE IF NOT EXISTS ledger_archives (
    user_id BIGINT UNSIGNED NOT NULL,
    ledger_month DATE NOT NULL,
    archived_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, ledger_month),
    CONSTRAINT fk_ledger_archives_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT chk_ledger_archives_month_start CHECK (EXTRACT(DAY FROM ledger_month) = 1)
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
  AND TABLE_NAME IN ('users', 'categories', 'transactions', 'budgets', 'ledger_archives', 'user_avatars', 'savings_goals')
ORDER BY TABLE_NAME;
SELECT kind, COUNT(*) AS category_count FROM categories WHERE user_id IS NULL GROUP BY kind ORDER BY kind;
