USE wiseledger;

SET @category_sql = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'categories' AND column_name = 'user_id'),
  'SELECT ''categories.user_id already exists'' AS migration_status',
  'ALTER TABLE categories
     ADD COLUMN user_id BIGINT UNSIGNED NULL,
     ADD COLUMN owner_key BIGINT UNSIGNED GENERATED ALWAYS AS (COALESCE(user_id, 0)) STORED,
     DROP INDEX uq_categories_kind_name,
     ADD UNIQUE KEY uq_categories_owner_kind_name (owner_key, kind, name),
     ADD KEY ix_categories_user (user_id),
     ADD CONSTRAINT fk_categories_user FOREIGN KEY (user_id) REFERENCES users (id)'
);
PREPARE category_stmt FROM @category_sql;
EXECUTE category_stmt;
DEALLOCATE PREPARE category_stmt;

SET @tags_sql = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'transactions' AND column_name = 'tags'),
  'SELECT ''transactions.tags already exists'' AS migration_status',
  'ALTER TABLE transactions ADD COLUMN tags JSON NOT NULL DEFAULT (JSON_ARRAY())'
);
PREPARE tags_stmt FROM @tags_sql;
EXECUTE tags_stmt;
DEALLOCATE PREPARE tags_stmt;

SELECT table_name, column_name
FROM information_schema.columns
WHERE table_schema = DATABASE() AND (
  (table_name = 'categories' AND column_name = 'user_id')
  OR (table_name = 'transactions' AND column_name = 'tags')
)
ORDER BY table_name;
