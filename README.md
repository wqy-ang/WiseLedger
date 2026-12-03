# WiseLedger

面向大学生的个人收支与预算管理网站。记录日常账单，设置月度预算，在报表中查看每月、每年的收支趋势与分类占比。预算只累计支出，达到 80% 和 100% 时分别提醒，超支后仍可继续记账。

前端使用原生 HTML、CSS、JavaScript，后端使用 Python、FastAPI、SQLAlchemy 和 PyMySQL。数据保存在 MySQL，密码使用 Argon2id 哈希。页面与接口由同一个 Uvicorn 进程提供。

| 页面 | 可用功能 |
|---|---|
| 收支明细 | 记账、编辑、软删除，按月份、类型、分类或标签筛选。支持 Excel 导入导出及月度归档 |
| 记账分类 | 使用预置分类，添加和管理自己的收入、支出分类 |
| 预算管理 | 设置月度总预算，查看用量、剩余额度与超支提示 |
| 统计分析 | 按日查看月报、按月查看年报。支持趋势缩放、趋势明细和分类饼图 |
| 管理员后台 | 查看账号，软删除、恢复或永久删除已停用的账号 |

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

在命令提示处输入本机 MySQL 管理员密码。也可以在 Navicat 用具备建库权限的账号运行仓库根目录的 `init.sql`。成功后可看到 `wiseledger` 数据库、五张表和 10 个预置收支分类。已有数据库请按迁移说明升级。见 [现有数据库升级](DATABASE.md#现有数据库升级)。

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

在浏览器访问首页。选择注册，登录后即可开始记账。服务窗口中的 `Ctrl+C` 可以停止服务，修改 `.env` 后需要重启。见 [WiseLedger 首页](http://127.0.0.1:8000/)。

### 5. 初始化本机管理员（可选）

在项目根目录另开 PowerShell，在提示处输入两次自定的管理员密码：

```powershell
.\.venv\Scripts\python.exe -m scripts.create_admin
```

固定管理员用户名为 `GPWWY666`，各安装自行设置密码。管理员和普通用户使用同一个登录页。软删除会停用账号及其会话，恢复账号后可以重新登录。管理员也可以永久删除已软删除的账号。永久删除会清除该账号的账单、预算、自定义分类和归档记录，无法撤销。接口文档可从管理员后台侧栏打开。见 [接口文档](http://127.0.0.1:8000/docs)。

## 从旧版升级

保留当前的 `.env` 和 MySQL 数据库。拉取新版后，使用启动网站的同一个 Python 环境重新安装依赖，然后按编号执行尚未应用的数据库迁移，再启动服务。服务重启后需要重新登录。见 [现有数据库升级](DATABASE.md#现有数据库升级)。

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

## 月度和年度收支报表

登录后进入「统计分析」，在「报表」中选择月度或年度。月报展示每天的收支趋势，年报展示每月的趋势。收入、支出与结余按所选期间汇总，分类饼图可在收入和支出之间切换。趋势明细可展开查看精确金额。

将鼠标移到趋势图上，滚轮向上放大金额轴，向下缩小。手机可用「＋」「−」调整。点击「重置缩放」可恢复全量范围。

报表以账单日期为准，仅统计当前账号未删除的账单。月报和年报分别由 `GET /api/reports/monthly/{month}` 与 `GET /api/reports/annual/{year}` 提供。

## 自定义分类与账单标签

普通用户可以在「记账分类」新增自己的收入或支出分类、改名和删除未被账单引用的分类。自定义分类只对创建者可见。已有账单会随分类改名显示新名称。

在「收支明细」新增或编辑账单时，可以用逗号分隔多个标签。每笔最多 10 个标签，每个标签最多 20 个字符，可按完整标签查询和导出。

## Excel 辅助记账

普通用户登录后，在「收支明细」可下载 Excel 模板、导入账单和导出当前查询的所有分页。清除筛选后可导出全部月份。导出只包含自己的有效账单。

导入支持 `.xlsx`，单个文件最大 5 MB。每次最多导入或导出 5000 条账单。首行表头依次为「日期、类型、分类、金额、备注、标签」。旧版五列表格仍可导入。模板的「填写说明」工作表会列出当前账号可用的分类。类型填「收入」或「支出」，日期使用 Excel 日期或 `YYYY-MM-DD`，金额为正数且最多两位小数，备注和标签选填。任一行校验失败时会提示行号，整批数据均不会写入。再次导入同一个文件会新增账单。

## 月度账本归档

在「收支明细」选择月份并查询，再点「归档账本」。归档后，账单可查看、统计和导出，新增、编辑、删除或导入该月账单前需要恢复归档。在「已归档月份」选择月份可以直接跳转，随后点「恢复账本」继续记账。

归档按账号和账单日期所属月份生效。Excel 中任一账单属于已归档月份时，整份工作簿均不写入。

## 快速验收

1. 注册一个测试账号，录入一笔收入和一笔支出，查看收支明细与首页合计。
2. 在一个没有支出记录的月份设置 ¥100 预算，依次记入 ¥80、¥20 和 ¥0.01，核对 80%、100% 和超支提示。
3. 新增一个自定义分类，给账单添加两个标签。按标签查询，导出并打开 Excel 核对数据。
4. 分别查看月报和年报，缩放趋势图，再切换分类饼图的收入和支出。
5. 在收支明细归档测试月份，验证该月账单可以查看及导出。恢复账本后，重新编辑一笔账单。
6. 初始化管理员后，软删除测试账号。确认账号无法登录，再恢复并重新登录。

## 项目文件

| 路径 | 用途 |
|---|---|
| `backend/` | 接口、ORM 模型、会话、Excel 处理、报表与归档逻辑 |
| `frontend/` | 总览、收支明细、分类、预算、报表和管理后台 |
| `init.sql` | 新数据库建表及预置分类 |
| `migrations/` | 按编号提供从管理员角色到月度归档的数据库升级脚本 |
| `scripts/create_admin.py` | 初始化本机管理员 |
| [DATABASE.md](DATABASE.md) | 数据库结构及迁移说明 |
| [DEVELOPMENT.md](DEVELOPMENT.md) | 项目开发过程与验证记录 |
| [DEVELOPMENT_CHECKLIST.md](DEVELOPMENT_CHECKLIST.md) | 开发工具与回归检查清单 |
