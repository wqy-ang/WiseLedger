USE wiseledger;

SET @ensure_role = IF(
    EXISTS(SELECT 1 FROM information_schema.columns
           WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'role'),
    'SELECT ''users.role already exists'' AS migration_status',
    'ALTER TABLE users ADD COLUMN role ENUM(''user'', ''admin'') NOT NULL DEFAULT ''user'' AFTER password_hash'
);
PREPARE role_migration FROM @ensure_role;
EXECUTE role_migration;
DEALLOCATE PREPARE role_migration;

SELECT column_type, column_default
FROM information_schema.columns
WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'role';
