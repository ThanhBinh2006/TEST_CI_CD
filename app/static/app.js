"use strict";

(() => {
  const STATUS_ORDER = ["todo", "in_progress", "done"];

  const STATUS_LABELS = {
    todo: "Cần làm",
    in_progress: "Đang làm",
    done: "Hoàn thành",
  };

  const NEXT_STATUS = {
    todo: "in_progress",
    in_progress: "done",
    done: "todo",
  };

  const NEXT_ACTION_LABELS = {
    todo: "Bắt đầu làm",
    in_progress: "Hoàn thành",
    done: "Mở lại",
  };

  const PRIORITY_LABELS = {
    low: "Ưu tiên thấp",
    medium: "Ưu tiên vừa",
    high: "Ưu tiên cao",
  };

  const EMPTY_MESSAGES = {
    all: {
      title: "Chưa có công việc nào",
      desc: "Hãy tạo công việc đầu tiên ở biểu mẫu bên cạnh để bắt đầu theo dõi tiến độ.",
    },
    todo: {
      title: "Không có việc cần làm",
      desc: "Tất cả công việc đã được bắt đầu hoặc hoàn thành.",
    },
    in_progress: {
      title: "Không có việc đang thực hiện",
      desc: "Hãy chuyển một đầu việc từ Cần làm sang Đang làm.",
    },
    done: {
      title: "Chưa có công việc hoàn thành",
      desc: "Các đầu việc đã xong sẽ hiển thị tại đây.",
    },
  };

  const state = {
    filter: "all",
    tasks: [],
    isSubmitting: false,
  };

  const dom = {
    healthBadge: document.getElementById("health-badge"),
    healthMeta: document.getElementById("health-meta"),
    statTotal: document.getElementById("stat-total"),
    statTodo: document.getElementById("stat-todo"),
    statInProgress: document.getElementById("stat-in-progress"),
    statDone: document.getElementById("stat-done"),
    statRate: document.getElementById("stat-rate"),
    progressTrack: document.getElementById("progress-track"),
    progressFill: document.getElementById("progress-fill"),
    createForm: document.getElementById("create-task-form"),
    titleInput: document.getElementById("task-title"),
    titleError: document.getElementById("title-error"),
    descInput: document.getElementById("task-description"),
    prioritySelect: document.getElementById("task-priority"),
    submitBtn: document.getElementById("submit-task-btn"),
    submitBtnText: document.getElementById("submit-btn-text"),
    formError: document.getElementById("form-error"),
    filterTabs: Array.from(document.querySelectorAll(".filter-tab")),
    visibleCount: document.getElementById("visible-count"),
    listError: document.getElementById("list-error"),
    loadingState: document.getElementById("loading-state"),
    emptyState: document.getElementById("empty-state"),
    emptyTitle: document.getElementById("empty-title"),
    emptyDesc: document.getElementById("empty-desc"),
    taskList: document.getElementById("task-list"),
    toastContainer: document.getElementById("toast-container"),
  };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function createSvgIcon(kind) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "15");
    svg.setAttribute("height", "15");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");

    if (kind === "cycle") {
      const p1 = document.createElementNS(svgNS, "polyline");
      p1.setAttribute("points", "17 1 21 5 17 9");
      const p2 = document.createElementNS(svgNS, "path");
      p2.setAttribute("d", "M3 11V9a4 4 0 0 1 4-4h14");
      const p3 = document.createElementNS(svgNS, "polyline");
      p3.setAttribute("points", "7 23 3 19 7 15");
      const p4 = document.createElementNS(svgNS, "path");
      p4.setAttribute("d", "M21 13v2a4 4 0 0 1-4 4H3");
      svg.append(p1, p2, p3, p4);
    } else if (kind === "trash") {
      const p1 = document.createElementNS(svgNS, "polyline");
      p1.setAttribute("points", "3 6 5 6 21 6");
      const p2 = document.createElementNS(svgNS, "path");
      p2.setAttribute("d", "M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6");
      const p3 = document.createElementNS(svgNS, "path");
      p3.setAttribute("d", "M10 11v6");
      const p4 = document.createElementNS(svgNS, "path");
      p4.setAttribute("d", "M14 11v6");
      const p5 = document.createElementNS(svgNS, "path");
      p5.setAttribute("d", "M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2");
      svg.append(p1, p2, p3, p4, p5);
    }

    return svg;
  }

  function formatDateTime(isoString) {
    if (!isoString) {
      return "";
    }
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) {
      return "";
    }
    try {
      return new Intl.DateTimeFormat("vi-VN", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(date);
    } catch {
      return date.toISOString().slice(0, 16).replace("T", " ");
    }
  }

  function extractErrorMessage(payload, fallback) {
    if (!payload) {
      return fallback;
    }
    if (typeof payload.detail === "string" && payload.detail.trim()) {
      return payload.detail;
    }
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0];
      if (first && typeof first.msg === "string") {
        return first.msg;
      }
    }
    if (typeof payload.message === "string" && payload.message.trim()) {
      return payload.message;
    }
    return fallback;
  }

  async function apiFetch(url, options = {}) {
    const headers = {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    };

    const response = await fetch(url, { ...options, headers });

    if (response.status === 204) {
      return null;
    }

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        data = await response.json();
      } catch {
        data = null;
      }
    }

    if (!response.ok) {
      const msg = extractErrorMessage(data, `Yêu cầu thất bại (HTTP ${response.status})`);
      throw new Error(msg);
    }

    return data;
  }

  function showToast(message, type = "success") {
    const toast = el("div", `toast toast-${type}`);
    const textSpan = el("span", "toast-message", message);
    const closeBtn = el("button", "toast-close", "×");
    closeBtn.type = "button";
    closeBtn.setAttribute("aria-label", "Đóng thông báo");

    const removeToast = () => {
      if (toast.parentNode) {
        toast.parentNode.removeChild(toast);
      }
    };

    closeBtn.addEventListener("click", removeToast);
    toast.append(textSpan, closeBtn);
    dom.toastContainer.appendChild(toast);

    window.setTimeout(removeToast, 3600);
  }

  function setInlineAlert(element, message) {
    if (!message) {
      element.textContent = "";
      element.hidden = true;
      return;
    }
    element.textContent = message;
    element.hidden = false;
  }

  function setTitleValidation(message) {
    if (!message) {
      dom.titleError.textContent = "";
      dom.titleError.hidden = true;
      dom.titleInput.classList.remove("is-invalid");
      dom.titleInput.removeAttribute("aria-invalid");
      return;
    }
    dom.titleError.textContent = message;
    dom.titleError.hidden = false;
    dom.titleInput.classList.add("is-invalid");
    dom.titleInput.setAttribute("aria-invalid", "true");
  }

  async function loadHealth() {
    try {
      const data = await apiFetch("/health");
      const isOk = data && data.status === "ok";
      dom.healthBadge.classList.remove("health-loading", "health-error", "health-ok");
      dom.healthBadge.classList.add(isOk ? "health-ok" : "health-error");

      const version = data && data.version ? `v${data.version}` : "v?";
      const env = data && data.environment ? data.environment : "unknown";
      dom.healthMeta.textContent = `${version} • ${env}`;
    } catch {
      dom.healthBadge.classList.remove("health-loading", "health-ok");
      dom.healthBadge.classList.add("health-error");
      dom.healthMeta.textContent = "Mất kết nối API";
    }
  }

  function renderStats(stats) {
    const total = Number(stats?.total ?? 0);
    const todo = Number(stats?.todo ?? 0);
    const inProgress = Number(stats?.in_progress ?? 0);
    const done = Number(stats?.done ?? 0);
    const rawRate = Number(stats?.completion_rate ?? 0);
    const clampedRate = Math.max(0, Math.min(100, Number.isFinite(rawRate) ? rawRate : 0));
    const displayRate = Number.isInteger(clampedRate)
      ? `${clampedRate}%`
      : `${clampedRate.toFixed(1)}%`;

    dom.statTotal.textContent = String(total);
    dom.statTodo.textContent = String(todo);
    dom.statInProgress.textContent = String(inProgress);
    dom.statDone.textContent = String(done);
    dom.statRate.textContent = displayRate;
    dom.progressFill.style.width = `${clampedRate}%`;
    dom.progressTrack.setAttribute("aria-valuenow", String(Math.round(clampedRate)));
  }

  async function loadStats() {
    try {
      const stats = await apiFetch("/api/stats");
      renderStats(stats);
    } catch {
      // Keep previous stats if transient failure occurs; task loader reports visible errors
    }
  }

  function buildTaskCard(task) {
    const status = STATUS_LABELS[task.status] ? task.status : "todo";
    const priority = PRIORITY_LABELS[task.priority] ? task.priority : "medium";

    const item = el("li", `task-card${status === "done" ? " is-done" : ""}`);
    item.dataset.taskId = String(task.id);

    const topRow = el("div", "task-card-top");
    const titleWrap = el("div", "task-title-wrap");
    const titleEl = el("h3", "task-title", task.title);
    titleWrap.appendChild(titleEl);

    if (task.description && String(task.description).trim().length > 0) {
      const descEl = el("p", "task-description", task.description);
      titleWrap.appendChild(descEl);
    }

    const badgesWrap = el("div", "task-badges");
    const priorityBadge = el(
      "span",
      `badge badge-priority-${priority}`,
      PRIORITY_LABELS[priority]
    );
    const statusBadge = el(
      "span",
      `badge badge-status-${status}`,
      STATUS_LABELS[status]
    );
    badgesWrap.append(priorityBadge, statusBadge);

    topRow.append(titleWrap, badgesWrap);

    const footerRow = el("div", "task-card-footer");
    const metaWrap = el("div", "task-meta");
    const idTag = el("span", "task-id", `#${task.id}`);
    metaWrap.appendChild(idTag);

    const formattedCreated = formatDateTime(task.created_at);
    if (formattedCreated) {
      const timeTag = el("span", "task-time", `Tạo lúc: ${formattedCreated}`);
      metaWrap.appendChild(timeTag);
    }

    const actionsWrap = el("div", "task-actions");

    const nextStatus = NEXT_STATUS[status];
    const cycleBtn = el("button", "btn-icon-action");
    cycleBtn.type = "button";
    cycleBtn.title = `Chuyển sang: ${STATUS_LABELS[nextStatus]}`;
    cycleBtn.append(createSvgIcon("cycle"), el("span", "", NEXT_ACTION_LABELS[status]));
    cycleBtn.addEventListener("click", () => {
      handleStatusChange(task.id, nextStatus, item);
    });

    const statusSelect = el("select", "status-select");
    statusSelect.setAttribute("aria-label", `Thay đổi trạng thái cho ${task.title}`);
    for (const key of STATUS_ORDER) {
      const opt = el("option", "", STATUS_LABELS[key]);
      opt.value = key;
      if (key === status) {
        opt.selected = true;
      }
      statusSelect.appendChild(opt);
    }
    statusSelect.addEventListener("change", (event) => {
      handleStatusChange(task.id, event.target.value, item);
    });

    const deleteBtn = el("button", "btn-icon-action btn-delete");
    deleteBtn.type = "button";
    deleteBtn.setAttribute("aria-label", `Xóa công việc ${task.title}`);
    deleteBtn.append(createSvgIcon("trash"), el("span", "", "Xóa"));
    deleteBtn.addEventListener("click", () => {
      handleDeleteTask(task.id, task.title, item);
    });

    actionsWrap.append(cycleBtn, statusSelect, deleteBtn);
    footerRow.append(metaWrap, actionsWrap);
    item.append(topRow, footerRow);

    return item;
  }

  function renderTasks(tasks) {
    dom.taskList.textContent = "";
    const count = Array.isArray(tasks) ? tasks.length : 0;
    dom.visibleCount.textContent = `${count} mục`;

    if (count === 0) {
      const emptyCopy = EMPTY_MESSAGES[state.filter] || EMPTY_MESSAGES.all;
      dom.emptyTitle.textContent = emptyCopy.title;
      dom.emptyDesc.textContent = emptyCopy.desc;
      dom.emptyState.hidden = false;
      return;
    }

    dom.emptyState.hidden = true;
    const fragment = document.createDocumentFragment();
    for (const task of tasks) {
      fragment.appendChild(buildTaskCard(task));
    }
    dom.taskList.appendChild(fragment);
  }

  async function loadTasks(showSpinner = true) {
    setInlineAlert(dom.listError, "");
    if (showSpinner) {
      dom.loadingState.hidden = false;
      dom.emptyState.hidden = true;
    }

    const query =
      state.filter !== "all" ? `?status=${encodeURIComponent(state.filter)}` : "";

    try {
      const tasks = await apiFetch(`/api/tasks${query}`);
      state.tasks = Array.isArray(tasks) ? tasks : [];
      renderTasks(state.tasks);
    } catch (err) {
      dom.taskList.textContent = "";
      dom.visibleCount.textContent = "0 mục";
      dom.emptyState.hidden = true;
      setInlineAlert(
        dom.listError,
        err instanceof Error ? err.message : "Không thể tải danh sách công việc."
      );
    } finally {
      dom.loadingState.hidden = true;
    }
  }

  async function refreshAll(showSpinner = false) {
    await Promise.all([loadTasks(showSpinner), loadStats()]);
  }

  async function handleCreateSubmit(event) {
    event.preventDefault();
    if (state.isSubmitting) {
      return;
    }

    setInlineAlert(dom.formError, "");
    const title = dom.titleInput.value.trim();
    const description = dom.descInput.value.trim();
    const priority = dom.prioritySelect.value || "medium";

    if (!title) {
      setTitleValidation("Vui lòng nhập tiêu đề công việc.");
      dom.titleInput.focus();
      return;
    }
    setTitleValidation("");

    state.isSubmitting = true;
    dom.submitBtn.disabled = true;
    dom.submitBtnText.textContent = "Đang thêm...";

    try {
      await apiFetch("/api/tasks", {
        method: "POST",
        body: JSON.stringify({
          title,
          description,
          priority,
        }),
      });

      dom.createForm.reset();
      dom.prioritySelect.value = "medium";
      showToast("Đã thêm công việc mới.", "success");
      await refreshAll(false);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Không thể tạo công việc.";
      setInlineAlert(dom.formError, message);
      showToast(message, "error");
    } finally {
      state.isSubmitting = false;
      dom.submitBtn.disabled = false;
      dom.submitBtnText.textContent = "Thêm công việc";
    }
  }

  async function handleStatusChange(taskId, newStatus, cardEl) {
    cardEl.classList.add("is-busy");
    try {
      await apiFetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
        method: "PATCH",
        body: JSON.stringify({ status: newStatus }),
      });
      showToast(`Đã chuyển sang "${STATUS_LABELS[newStatus] || newStatus}".`, "success");
      await refreshAll(false);
    } catch (err) {
      cardEl.classList.remove("is-busy");
      const message = err instanceof Error ? err.message : "Cập nhật trạng thái thất bại.";
      showToast(message, "error");
      await loadTasks(false);
    }
  }

  async function handleDeleteTask(taskId, taskTitle, cardEl) {
    cardEl.classList.add("is-busy");
    try {
      await apiFetch(`/api/tasks/${encodeURIComponent(taskId)}`, {
        method: "DELETE",
      });
      showToast(`Đã xóa "${taskTitle}".`, "success");
      await refreshAll(false);
    } catch (err) {
      cardEl.classList.remove("is-busy");
      const message = err instanceof Error ? err.message : "Không thể xóa công việc.";
      showToast(message, "error");
    }
  }

  function handleFilterClick(selectedFilter) {
    if (state.filter === selectedFilter) {
      return;
    }
    state.filter = selectedFilter;

    for (const tab of dom.filterTabs) {
      const isMatch = tab.dataset.filter === selectedFilter;
      tab.classList.toggle("is-active", isMatch);
      tab.setAttribute("aria-selected", isMatch ? "true" : "false");
    }

    loadTasks(true);
  }

  function bindEvents() {
    dom.createForm.addEventListener("submit", handleCreateSubmit);
    dom.titleInput.addEventListener("input", () => {
      if (dom.titleInput.value.trim()) {
        setTitleValidation("");
      }
      setInlineAlert(dom.formError, "");
    });

    for (const tab of dom.filterTabs) {
      tab.addEventListener("click", () => {
        const filter = tab.dataset.filter || "all";
        handleFilterClick(filter);
      });
    }
  }

  function init() {
    bindEvents();
    loadHealth();
    refreshAll(true);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
