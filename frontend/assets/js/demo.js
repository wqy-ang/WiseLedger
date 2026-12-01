"use strict";

const status = document.querySelector("#load-status");
const banner = status.closest(".connection");
const reload = document.querySelector("#reload");
const openLocal = document.querySelector("#open-local");
const localSite = openLocal.href;
const total = document.querySelector("#total-count");
const groups = {
  income: {
    list: document.querySelector("#income-list"),
    count: document.querySelector("#income-count"),
  },
  expense: {
    list: document.querySelector("#expense-list"),
    count: document.querySelector("#expense-count"),
  },
};

function showStatus(message, state) {
  status.textContent = message;
  banner.dataset.state = state;
}

function renderItems(list, items, emptyMessage) {
  if (!items.length) {
    const placeholder = document.createElement("li");
    placeholder.className = "empty";
    placeholder.textContent = emptyMessage;
    list.replaceChildren(placeholder);
    return;
  }

  list.replaceChildren(...items.map(({ name }) => {
    const item = document.createElement("li");
    item.textContent = name;
    return item;
  }));
}

function showUnavailable(message) {
  total.textContent = "—";
  for (const { list, count } of Object.values(groups)) {
    count.textContent = "—";
    renderItems(list, [], "等待数据库连接");
  }
  showStatus(message, "error");
}

async function loadCategories() {
  reload.disabled = true;
  showStatus("正在读取分类…", "loading");
  try {
    const response = await fetch("/api/categories", { cache: "no-store" });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "读取分类失败，请重试。");
    }
    const categories = await response.json();
    total.textContent = String(categories.length);
    for (const [kind, { list, count }] of Object.entries(groups)) {
      const items = categories.filter((category) => category.kind === kind);
      count.textContent = String(items.length);
      renderItems(list, items, "暂无分类");
    }
    showStatus(`已读取 ${categories.length} 个分类`, "success");
  } catch (error) {
    showUnavailable(error instanceof Error ? error.message : "读取分类失败，请重试。");
  } finally {
    reload.disabled = false;
  }
}

if (location.protocol === "file:") {
  document.querySelector("#home-link").href = localSite;
  reload.hidden = true;
  openLocal.hidden = false;
  showUnavailable("你正在打开本地文件。请启动 FastAPI 后，通过本地网站查看数据库分类。");
} else {
  document.querySelector("#docs-link").href = "/docs";
  reload.addEventListener("click", loadCategories);
  loadCategories();
}
