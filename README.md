# 智账 WiseLedger

面向大学生的个人收支与预算管理网站。注册后可以记录收入和支出、按月查询账单、设置总预算，并回顾各分类的金额和占比。预算只累计支出，达到 80% 和 100% 时分别提醒，超支后仍可继续记账。

前端使用原生 HTML、CSS、JavaScript，后端使用 FastAPI、SQLAlchemy 和 PyMySQL。数据保存在 MySQL，密码使用 Argon2id 哈希。普通用户有独立账本，管理员通过单独后台管理注册账号。

## 在 Windows 本地运行

安装 Git、Python 3.14 和 MySQL 8.0.16 或更高版本的 MySQL 8.0，MySQL 8.4 也可使用。原生前端资源随项目提供，由 FastAPI 一并托管。

### 1. 克隆源码并安装依赖

在 PowerShell 执行：

```powershell
git clone https://github.com/wqy-ang/WiseLedger.git
Set-Location WiseLedger
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

如果 Windows 上通过 Python Launcher 安装 Python，可将创建虚拟环境的一行改为 `py -3.14 -m venv .venv`。

### 2. 初始化数据库

启动 MySQL 服务，在项目根目录执行：

```powershell
cmd.exe /d /c 'mysql --protocol=TCP --host=127.0.0.1 --port=3306 --user=root --password --default-character-set=utf8mb4 < init.sql'
```

在命令提示处输入本机 MySQL 管理员密码。也可以在 Navicat 用具备建库权限的账号运行仓库根目录的 `init.sql`。成功后可看到 `wiseledger` 数据库、四张表和 10 个预置收支分类。如果已经有一份早期版本的 WiseLedger 数据库，请先按 [数据库说明](DATABASE.md#管理员初始化) 更新角色字段。

以 MySQL 管理员身份执行以下语句，先把示例中的应用密码换成本机自定密码。已有对应的本机应用账号时，可以保留该账号并确认已有下列授权。

```sql
CREATE USER 'wiseledger_app'@'127.0.0.1' IDENTIFIED BY 'change-this-to-your-local-password';
GRANT SELECT, INSERT, UPDATE, DELETE ON wiseledger.* TO 'wiseledger_app'@'127.0.0.1';
```

### 3. 填写本地配置

首次配置时，在项目根目录执行：

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

打开 `.env`，将 `DB_PASSWORD` 填为应用账号密码。数据库地址、端口、库名或账户与模板不同时，修改对应字段。

| 配置项 | 本机示例 |
|---|---|
| `DB_HOST` | `127.0.0.1` |
| `DB_PORT` | `3306` |
| `DB_NAME` | `wiseledger` |
| `DB_USER` | `wiseledger_app` |
| `DB_PASSWORD` | 本机 MySQL 应用账号密码 |
| `CORS_ORIGINS` | 留空，页面与接口由同一个 FastAPI 服务提供 |

`.env` 是每台电脑各自的私有配置，已列入 Git 忽略规则。

### 4. 启动网站

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

在浏览器打开 [智账首页](http://127.0.0.1:8000/)。选择注册，登录后即可开始记账。接口调试页位于 [FastAPI /docs](http://127.0.0.1:8000/docs)。服务窗口中的 `Ctrl+C` 可以停止服务，修改 `.env` 后需要重启。

### 5. 初始化本机管理员（可选）

在项目根目录另开 PowerShell，在提示处输入两次自定的管理员密码：

```powershell
.\.venv\Scripts\python.exe -m scripts.create_admin
```

固定管理员用户名为 `GPWWY666`，各安装自行设置密码。管理员和普通用户使用同一个登录页。管理员可查看注册用户并确认注销，注销会删除该用户的账号、收支和预算记录。

## 快速验收

1. 注册一个测试账号，录入一笔收入和一笔支出，查看收支明细与首页合计。
2. 在同一个月设置 ¥100 的预算，依次记录 ¥80、¥20 和 ¥0.01 的支出，检查 80%、100% 和超支状态，并切到统计页核对分类金额。
3. 初始化管理员后，在管理后台查看测试账号。仅选择这个测试账号验证注销，再确认该账号无法登录。

## 项目文件

| 路径 | 用途 |
|---|---|
| `backend/` | 接口、ORM 模型、密码哈希、会话和月度报表逻辑 |
| `frontend/` | 首页、记账弹窗、预算、统计、登录和管理后台 |
| `init.sql` | 新数据库建表及预置分类 |
| `migrations/002_admin.sql` | 从早期版本升级用户角色字段 |
| `scripts/create_admin.py` | 初始化本机管理员 |
| [DATABASE.md](DATABASE.md) | 数据库结构及迁移说明 |
| [DEVELOPMENT.md](DEVELOPMENT.md) | 项目开发过程与验证记录 |
