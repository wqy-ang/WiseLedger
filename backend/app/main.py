from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import (
    get_redoc_html,
    get_swagger_ui_html,
    get_swagger_ui_oauth2_redirect_html,
)
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from .config import ConfigurationError, load_cors_origins
from .routers.admin import router as admin_router
from .routers.archives import router as archives_router
from .routers.auth import OptionalAccount, require_admin, router as auth_router
from .routers.categories import router as categories_router
from .routers.monthly import router as monthly_router
from .routers.profile import router as profile_router
from .routers.transactions import router as transactions_router

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(title="智账", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(load_cors_origins()),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(archives_router)
app.include_router(categories_router)
app.include_router(transactions_router)
app.include_router(monthly_router)
app.include_router(profile_router)
app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api/auth/"):
        return JSONResponse(status_code=422, content={"detail": "账号或密码格式不正确。"})
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(ConfigurationError)
async def configuration_error(_request: Request, _exc: ConfigurationError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "请先配置项目的数据库账号。"})


@app.exception_handler(SQLAlchemyError)
async def database_error(_request: Request, _exc: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "数据库暂不可用，请稍后重试。"})


def redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303, headers={"Cache-Control": "no-store"})


def page(file_name: str) -> FileResponse:
    return FileResponse(FRONTEND_DIR / file_name, media_type="text/html",
                        headers={"Cache-Control": "no-store"})


def ordinary_page(file_name: str, account: OptionalAccount) -> Response:
    if account is None:
        return page(file_name)
    if account.role == "admin":
        return redirect("/admin")
    markup = (FRONTEND_DIR / file_name).read_text(encoding="utf-8")
    themed_markup = markup.replace('<html lang="zh-CN">', f'<html lang="zh-CN" data-theme="{account.theme}">', 1)
    return HTMLResponse(themed_markup, headers={"Cache-Control": "private, no-store"})


@app.get("/", include_in_schema=False)
@app.get("/budgets", include_in_schema=False)
@app.get("/statistics", include_in_schema=False)
def index(account: OptionalAccount) -> Response:
    return ordinary_page("index.html", account)


@app.get("/login", include_in_schema=False)
@app.get("/register", include_in_schema=False)
def account_page(account: OptionalAccount) -> Response:
    if account is not None and account.role == "admin":
        return redirect("/admin")
    return page("pages/auth.html")


@app.get("/transactions", include_in_schema=False)
def transactions_page(account: OptionalAccount) -> Response:
    return ordinary_page("pages/transactions.html", account)


@app.get("/categories", include_in_schema=False)
def categories_page(account: OptionalAccount) -> Response:
    return ordinary_page("pages/categories.html", account)


@app.get("/profile", include_in_schema=False)
def profile_page(account: OptionalAccount) -> Response:
    if account is None:
        return redirect("/login?next=%2Fprofile")
    return ordinary_page("pages/profile.html", account)


@app.get("/admin", include_in_schema=False)
def admin_page(account: OptionalAccount) -> Response:
    if account is None:
        return redirect("/login")
    if account.role != "admin":
        return redirect("/")
    return page("pages/admin.html")


@app.get("/openapi.json", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_openapi() -> JSONResponse:
    return JSONResponse(app.openapi(), headers={"Cache-Control": "no-store"})


@app.get("/docs", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_swagger(request: Request) -> Response:
    prefix = request.scope.get("root_path", "").rstrip("/")
    response = get_swagger_ui_html(
        openapi_url=f"{prefix}/openapi.json",
        oauth2_redirect_url=f"{prefix}/docs/oauth2-redirect",
        title=f"{app.title} · 接口文档",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/docs/oauth2-redirect", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_swagger_redirect() -> Response:
    response = get_swagger_ui_oauth2_redirect_html()
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/redoc", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_redoc(request: Request) -> Response:
    prefix = request.scope.get("root_path", "").rstrip("/")
    response = get_redoc_html(openapi_url=f"{prefix}/openapi.json", title=f"{app.title} · ReDoc")
    response.headers["Cache-Control"] = "no-store"
    return response
