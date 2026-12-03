USE wiseledger;

SET @soft_user_sql = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'is_deleted'),
  'SELECT ''users.is_deleted already exists'' AS migration_status',
  'ALTER TABLE users ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0'
);
PREPARE soft_user_stmt FROM @soft_user_sql;
EXECUTE soft_user_stmt;
DEALLOCATE PREPARE soft_user_stmt;

SET @soft_transaction_sql = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'transactions' AND column_name = 'is_deleted'),
  'SELECT ''transactions.is_deleted already exists'' AS migration_status',
  'ALTER TABLE transactions ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0'
);
PREPARE soft_transaction_stmt FROM @soft_transaction_sql;
EXECUTE soft_transaction_stmt;
DEALLOCATE PREPARE soft_transaction_stmt;

SELECT table_name, column_name, column_default
FROM information_schema.columns
WHERE table_schema = DATABASE() AND table_name IN ('users', 'transactions')
  AND column_name = 'is_deleted'
ORDER BY table_name;
