USE wiseledger;

SET @theme_migration = IF(
    EXISTS (
        SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'theme'
    ),
    'SELECT ''users.theme already exists'' AS migration_status',
    'ALTER TABLE users ADD COLUMN theme ENUM(''teal'', ''blue'', ''violet'', ''amber'') NOT NULL DEFAULT ''teal'''
);
PREPARE migration FROM @theme_migration;
EXECUTE migration;
DEALLOCATE PREPARE migration;
