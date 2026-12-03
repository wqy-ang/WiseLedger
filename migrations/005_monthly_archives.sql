USE wiseledger;

CREATE TABLE IF NOT EXISTS ledger_archives (
    user_id BIGINT UNSIGNED NOT NULL,
    ledger_month DATE NOT NULL,
    archived_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, ledger_month),
    CONSTRAINT fk_ledger_archives_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT chk_ledger_archives_month_start CHECK (EXTRACT(DAY FROM ledger_month) = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
