# WiseLedger 数据库说明

数据库使用 MySQL，在本机通过 `127.0.0.1:3306` 访问。初始化脚本 `init.sql` 与本文放在同一目录。开发验收使用 MySQL 8.0.45。脚本要求 MySQL 8.0.16 或以上的 8.0 版本，也可以用于 MySQL 8.4。新建表使用 InnoDB 和 `utf8mb4`。

## 初始化

在项目根目录的 Windows PowerShell 运行以下命令。提示 `Enter password` 时输入本机 MySQL 管理员密码，按 Enter。若你用的是其他有建库权限的账号，把 `root` 换成该用户名。

```powershell
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < init.sql'
```

全新数据库导入后应看到库名 `wiseledger`、五张 InnoDB 表，以及 4 个收入分类、6 个支出分类。脚本可重复执行，保留已有数据并补齐缺少的默认分类。已有同名表的结构应与本脚本一致，后续结构变动通过单独迁移处理。

## 数据表

| 表 | 用途与约束 |
|---|---|
| `users` | 用户账号。用户名唯一，`password_hash` 保存后端生成的密码哈希，`role` 标识普通用户或管理员。`is_deleted` 标识账号是否停用。 |
| `categories` | `user_id` 为空时是共享分类，有值时仅该用户可用。`owner_key` 从 `user_id` 生成，保证同一归属、类型和名称的组合唯一。已有账单的分类可改名。删除仅支持没有关联账单的自定义分类。 |
| `transactions` | 每笔账单归属一个用户和一个分类，外键校验类型一致。金额为正数，用 `DECIMAL(12,2)` 存储。`occurred_on` 是账单日期。`tags` 是默认空列表的 JSON 字段。`is_deleted` 为 1 的账单从明细、总览、预算、报表和导出中排除。 |
| `budgets` | 每位用户每月最多一条总预算。`budget_month` 用该月第一天表示，例如 `2026-12-01`。预算金额为正数，提醒阈值默认 80%。 |
| `ledger_archives` | 每位用户每月最多一条归档记录。按当月第一天保存月份，永久删除账号时一并清除。 |

报表按登录用户和账单日期汇总。月报逐日聚合，年报逐月聚合。预算只累计当月支出，按「当月支出 ÷ 当月预算 × 100」计算用量。归档通过独立表记录状态，账单仍参与报表、预算和导出。入账、编辑、删除和批量导入在写入前检查对应月份的归档状态。

## 后端连接

| 环境变量 | 本地开发值 |
|---|---|
| `DB_HOST` | `127.0.0.1` |
| `DB_PORT` | `3306` |
| `DB_NAME` | `wiseledger` |
| `DB_USER` | 本机开发账号，例如 `wiseledger_app` |
| `DB_PASSWORD` | 该账号的本地密码 |

初始化使用有建库权限的账号。运行 FastAPI 时建议另建仅能访问 `wiseledger` 的本地账号，日常功能通常只需 `SELECT`、`INSERT`、`UPDATE`、`DELETE`。应用读取上述环境变量并通过 SQLAlchemy + PyMySQL 连接，连接字符集使用 `utf8mb4`。密码保存在本地配置中，提交项目时排除含密码的文件。

开发账号准备好后，可用以下命令验证账号是否能访问该库：

```powershell
mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=wiseledger_app --password --database=wiseledger --execute="SELECT DATABASE(), VERSION(); SHOW TABLES;"
```

## 现有数据库升级

现有数据库按编号执行缺少的迁移。全新安装运行 `init.sql` 即可建好最新结构。

| 脚本 | 新增内容 |
|---|---|
| `002_admin.sql` | `users.role` 与角色默认值 |
| `003_soft_delete.sql` | `users.is_deleted` 和 `transactions.is_deleted`。旧账号和账单默认有效 |
| `004_categories_and_tags.sql` | 私有分类归属与 `transactions.tags`。历史分类保留为共享分类，旧账单标签为空 |
| `005_monthly_archives.sql` | `ledger_archives` 归档表。历史月份默认可编辑 |

在项目根目录运行所需命令，各条命令提示时输入本机 MySQL 管理员密码。也可在 Navicat 按编号运行脚本。

```powershell
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < migrations\002_admin.sql'
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < migrations\003_soft_delete.sql'
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < migrations\004_categories_and_tags.sql'
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < migrations\005_monthly_archives.sql'
```

迁移完成后，确认 `transactions` 含 `is_deleted`、`tags` 两列，`categories` 含 `user_id`，数据库含 `ledger_archives` 表。

管理员恢复账号时，账单的软删除状态与月份的归档状态会保留。永久删除已停用账号时，后端在同一事务中清理账单、预算、自定义分类、归档记录和账号。

## 管理员初始化

MySQL 应用账号和 `.env` 配置完成后，在项目根目录执行 `.\.venv\Scripts\python.exe -m scripts.create_admin`，按提示输入两次自定的管理员密码。脚本为固定账号 `GPWWY666` 存储 Argon2id 哈希，已有账号发生冲突时会停止。
