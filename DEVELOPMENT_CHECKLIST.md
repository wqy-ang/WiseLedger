# WiseLedger 开发清单

适用于在 Windows 上运行、修改和验收 WiseLedger。首次安装和数据库升级步骤见 [README.md](README.md) 与 [DATABASE.md](DATABASE.md)。

## 开发工具与环境

| 工具或依赖 | 用途 |
|---|---|
| 原生 HTML、CSS、JavaScript | 页面、表单、移动端样式及 `fetch` 请求。前端源码由 FastAPI 托管，无需单独构建 |
| Python 3.14、FastAPI、Uvicorn | Python 运行后端，FastAPI 提供页面和 API，Uvicorn 启动服务 |
| SQLAlchemy 2.0、PyMySQL、MySQL | ORM、MySQL 驱动与数据库。本机验证使用 Python 3.14.6 与 MySQL 8.0.45 |
| python-dotenv、argon2-cffi | 读取本机配置，生成和校验 Argon2id 密码哈希 |
| openpyxl、defusedxml | 生成和读取 Excel 工作簿，处理工作簿的 XML |
| Git、编辑器、Edge | 版本管理、编写源码、检查页面和网络请求 |
| Navicat 或 MySQL 客户端 | 执行建表与迁移，检查表结构和测试数据 |

## 在新电脑上开始

- [ ] 克隆仓库，选择 Python 3.14 解释器，创建独立的虚拟环境并安装 `backend/requirements.txt` 的依赖。
- [ ] 创建数据库并导入 `init.sql`。现有库执行尚未应用的迁移。核对 `users`、`categories`、`transactions`、`budgets` 和 `ledger_archives` 五张表。
- [ ] 用 `.env.example` 创建本机 `.env`，填入 MySQL 应用账号。提交源码前检查暂存内容，确认其中没有本机配置、密码和真实账本。
- [ ] 启动服务并在浏览器访问 `http://127.0.0.1:8000`。需要调试接口时，初始化本机管理员并从后台打开接口文档。

## 回归检查

- [ ] 用两个临时账号核对登录、账单、私有分类和标签筛选的隔离。
- [ ] 录入带小数的金额，核对明细、月度预算的 80% 和 100% 提醒。
- [ ] 核对 Excel 模板、错误行提示、整批拒绝和多页导出。
- [ ] 用不同月份的账单核对月报、年报、分类占比和金额轴缩放。
- [ ] 归档一个测试月份，检查明细与导出。验证新增、编辑、删除及导入受限，再恢复后重新记账。
- [ ] 用临时账号验证管理员软删除、恢复、永久删除。
