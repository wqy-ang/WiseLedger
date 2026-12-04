"use strict";

(() => {
  const menu = document.querySelector("[data-user-menu]");
  if (!menu) return;

  const routes = [
    ["/", "收支总览"],
    ["/transactions", "收支明细"],
    ["/budgets", "预算管理"],
    ["/statistics", "统计分析"],
    ["/categories", "记账分类"],
    ["/profile", "个人中心"],
  ];
  const filePreview = location.protocol === "file:";
  const current = filePreview ? menu.dataset.userMenu : location.pathname;
  const links = routes.map(([path, label]) => {
    const link = document.createElement("a");
    link.href = filePreview ? "http://127.0.0.1:8000" + path : path;
    link.textContent = label;
    if (path === current) {
      link.className = "nav-current";
      link.setAttribute("aria-current", "page");
    }
    return link;
  });
  menu.replaceChildren(...links);
})();
