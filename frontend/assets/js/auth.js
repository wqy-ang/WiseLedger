"use strict";

const isRegister = location.pathname === "/register";
const params = new URLSearchParams(location.search);
const allowedPages = ["/", "/transactions", "/budgets", "/statistics", "/profile"];
function safeReturnTarget(value) {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/";
  const url = new URL(value, location.origin);
  if (url.origin !== location.origin || !allowedPages.includes(url.pathname)) return "/";
  const safeQuery = new URLSearchParams();
  const month = url.searchParams.get("month") || "";
  if (/^[1-9][0-9]{3}-(0[1-9]|1[0-2])$/.test(month)) safeQuery.set("month", month);
  if (url.pathname === "/transactions" && url.searchParams.get("add") === "1") safeQuery.set("add", "1");
  return url.pathname + (safeQuery.size ? "?" + safeQuery : "");
}
const nextPage = safeReturnTarget(params.get("next"));
const returnQuery = nextPage === "/" ? "" : "next=" + encodeURIComponent(nextPage);
const form = document.querySelector("#auth-form");
const password = document.querySelector("#password");
const submit = document.querySelector("#auth-submit");
const status = document.querySelector("#auth-status");

function showStatus(message, state) {
  status.textContent = message;
  status.dataset.state = state;
  status.hidden = false;
}

if (isRegister) {
  document.title = "注册 · 智账";
  document.querySelector("#auth-title").textContent = "注册智账";
  document.querySelector("#account-location").textContent = "注册";
  document.querySelector("#account-location").href = "/register";
  document.querySelector("#password-hint").hidden = false;
  document.querySelector("#switch-text").textContent = "已有账号？";
  const switchLink = document.querySelector("#switch-link");
  switchLink.href = returnQuery ? "/login?" + returnQuery : "/login";
  switchLink.textContent = "去登录";
  password.autocomplete = "new-password";
  password.minLength = 8;
  submit.textContent = "注册";
} else {
  document.title = "登录 · 智账";
  document.querySelector("#account-location").textContent = "登录";
  if (returnQuery) {
    document.querySelector("#switch-link").href = "/register?" + returnQuery;
  }
  if (params.get("password_changed") === "1") {
    showStatus("密码已修改，请使用新密码登录。", "success");
  } else if (params.get("registered") === "1") {
    showStatus("注册成功，请登录。", "success");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  status.hidden = true;
  submit.disabled = true;
  try {
    const endpoint = isRegister ? "/api/auth/register" : "/api/auth/login";
    const response = await fetch(endpoint, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: form.elements.username.value,
        password: password.value,
      }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      showStatus(body.detail || "请求未完成，请重试。", "error");
      return;
    }
    const loginTarget = "/login?registered=1" + (returnQuery ? "&" + returnQuery : "");
    const account = await response.json();
    const destination = account.role === "admin" ? "/admin" : nextPage;
    location.assign(isRegister ? loginTarget : destination);
  } catch {
    showStatus("无法访问本地服务，请启动 FastAPI 后重试。", "error");
  } finally {
    password.value = "";
    submit.disabled = false;
  }
});
