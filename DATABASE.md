# WiseLedger 数据库说明

数据库使用 MySQL，在本机通过 `127.0.0.1:3306` 访问。初始化脚本 `init.sql` 与本文放在同一目录。开发验收使用 MySQL 8.0.45。脚本要求 MySQL 8.0.16 或以上的 8.0 版本，也可以用于 MySQL 8.4。新建表使用 InnoDB 和 `utf8mb4`。

## 初始化

在项目根目录的 Windows PowerShell 运行以下命令。提示 `Enter password` 时输入本机 MySQL 管理员密码，按 Enter。若你用的是其他有建库权限的账号，把 `root` 换成该用户名。

```powershell
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < init.sql'
```

全新数据库导入后应看到库名 `wiseledger`、四张 InnoDB 表，以及 4 个收入分类、6 个支出分类。脚本可重复执行，保留已有数据并补齐缺少的默认分类。已有同名表的结构应与本脚本一致，后续结构变动通过单独迁移处理。

## 数据表

| 表 | 用途与约束 |
|---|---|
| `users` | 用户账号。用户名唯一，`password_hash` 保存后端生成的密码哈希，`role` 标识普通用户或管理员。 |
| `categories` | 全站共用的预置分类。收入和支出分别使用 `income`、`expense`，同一类型下的分类名唯一。 |
| `transactions` | 每笔收支归属一个用户和一个分类。外键要求收支类型与分类一致。金额为正数，用 `DECIMAL(12,2)` 存储，类型决定收入或支出。`occurred_on` 是实际发生日期。 |
| `budgets` | 每位用户每月最多一条总预算。`budget_month` 用该月第一天表示，例如 `2026-12-01`。预算金额为正数，提醒阈值默认 80%。 |

月度收入、月度支出和分类支出从 `transactions` 按用户及实际发生日期查询。预算查询只累计支出。已支出比例按「当月支出 ÷ 当月预算 × 100」计算，达到阈值时提示，达到 100% 时显示已达上限，仍可继续记账。余额、汇总和提醒状态由后端根据数据计算。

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

## 管理员初始化

已有数据库先以有权限的账号执行 `migrations/002_admin.sql`，为 `users` 表补齐角色字段。新数据库的 `init.sql` 已包含这个字段。已有数据库可在项目根目录执行：

```powershell
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < migrations\002_admin.sql'
```

MySQL 应用账号和 `.env` 配置完成后，在项目根目录执行 `.\.venv\Scripts\python.exe -m scripts.create_admin`，按提示输入两次自定的管理员密码。脚本为固定账号 `GPWWY666` 存储 Argon2id 哈希，已有账号发生冲突时会停止。
