USE wiseledger;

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
