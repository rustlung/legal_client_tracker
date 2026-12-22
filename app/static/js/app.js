const STATUSES = [
  { value: "new", label: "Новый" },
  { value: "in_progress", label: "В работе" },
  { value: "closed", label: "Закрыт" },
];

const state = {
  clients: [],
  lastFocusedElement: null,
  toastTimer: null,
};

const elements = {};

function initElements() {
  elements.openModalButton = document.getElementById("open-client-modal");
  elements.modal = document.getElementById("client-modal");
  elements.closeModalButton = document.getElementById("close-client-modal");
  elements.cancelModalButton = document.getElementById("cancel-client-modal");
  elements.form = document.getElementById("client-form");
  elements.formError = document.getElementById("client-form-error");
  elements.saveButton = document.getElementById("save-client-button");
  elements.nameInput = document.getElementById("client-name");
  elements.phoneInput = document.getElementById("client-phone");
  elements.statusInput = document.getElementById("client-status");
  elements.statsStatus = document.getElementById("stats-status");
  elements.statsError = document.getElementById("stats-error");
  elements.statsErrorText = document.getElementById("stats-error-text");
  elements.retryStats = document.getElementById("retry-stats");
  elements.clientsStatus = document.getElementById("clients-status");
  elements.clientsError = document.getElementById("clients-error");
  elements.clientsErrorText = document.getElementById("clients-error-text");
  elements.retryClients = document.getElementById("retry-clients");
  elements.retryClientsError = document.getElementById("retry-clients-error");
  elements.tableWrap = document.getElementById("clients-table-wrap");
  elements.tableBody = document.getElementById("clients-table-body");
  elements.emptyState = document.getElementById("clients-empty");
  elements.toast = document.getElementById("toast");
  elements.notificationPreview = document.getElementById("client-notification-preview");
}

function initEventListeners() {
  elements.openModalButton?.addEventListener("click", openClientModal);
  elements.closeModalButton?.addEventListener("click", closeClientModal);
  elements.cancelModalButton?.addEventListener("click", closeClientModal);
  elements.form?.addEventListener("submit", submitClientForm);
  elements.retryStats?.addEventListener("click", loadStats);
  elements.retryClients?.addEventListener("click", loadClients);
  elements.retryClientsError?.addEventListener("click", loadClients);

  elements.modal?.addEventListener("click", (event) => {
    if (event.target === elements.modal) {
      closeClientModal();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !elements.modal.hidden) {
      closeClientModal();
    }
  });
}

async function requestJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch (error) {
    throw new Error("Сервер недоступен. Проверьте соединение и попробуйте снова.");
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    throw new Error(extractApiError(data, response.status));
  }

  return data;
}

function extractApiError(data, status) {
  if (Array.isArray(data?.detail)) {
    return data.detail
      .map(formatValidationError)
      .join(" ");
  }

  if (typeof data?.detail === "string") {
    return data.detail;
  }

  if (status === 422) {
    return "Проверьте обязательные поля и формат данных.";
  }

  return "Не удалось выполнить запрос. Попробуйте еще раз.";
}

function formatValidationError(item) {
  const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
  const fieldMessages = {
    name: "Имя клиента обязательно для заполнения",
    phone: "Телефон обязателен для заполнения",
    status: "Выберите корректный статус",
    email_to: "Укажите корректный email",
    telegram_chat_id: "Укажите Telegram chat ID",
  };

  if (field && fieldMessages[field]) {
    return fieldMessages[field];
  }

  return (item.msg || "Проверьте введенные данные.").replace(/^Value error,\s*/i, "");
}

async function loadStats() {
  setStatsLoading(true);
  hideError(elements.statsError);

  try {
    const stats = await requestJson("/api/stats");
    renderStats(stats);
    elements.statsStatus.textContent = "Счетчики обновлены";
  } catch (error) {
    showError(elements.statsError, elements.statsErrorText, error.message);
    elements.statsStatus.textContent = "Ошибка загрузки статистики";
  } finally {
    setStatsLoading(false);
  }
}

async function loadClients() {
  setClientsLoading(true);
  hideError(elements.clientsError);

  try {
    state.clients = await requestJson("/api/clients");
    renderClients();
    elements.clientsStatus.textContent = state.clients.length ? `Клиентов: ${state.clients.length}` : "Список пуст";
  } catch (error) {
    state.clients = [];
    elements.tableWrap.hidden = true;
    elements.emptyState.hidden = true;
    showError(elements.clientsError, elements.clientsErrorText, error.message);
    elements.clientsStatus.textContent = "Ошибка загрузки клиентов";
  } finally {
    setClientsLoading(false);
  }
}

function renderStats(stats) {
  ["new", "in_progress", "closed", "total"].forEach((key) => {
    const node = document.querySelector(`[data-stat="${key}"]`);
    if (node) {
      node.textContent = String(stats[key] ?? 0);
    }
  });
}

function renderClients() {
  elements.tableBody.replaceChildren();

  if (state.clients.length === 0) {
    elements.tableWrap.hidden = true;
    elements.emptyState.hidden = false;
    return;
  }

  elements.tableWrap.hidden = false;
  elements.emptyState.hidden = true;

  state.clients.forEach((client) => {
    elements.tableBody.appendChild(createClientRow(client));
  });
}

function createClientRow(client) {
  const row = document.createElement("tr");
  row.dataset.clientId = String(client.id);

  const nameCell = document.createElement("td");
  nameCell.className = "client-cell--name";
  const name = document.createElement("span");
  name.className = "client-name";
  name.textContent = client.name;
  nameCell.appendChild(name);

  const phoneCell = document.createElement("td");
  phoneCell.className = "client-cell--phone";
  const phone = document.createElement("span");
  phone.className = "client-cell__value";
  phone.textContent = client.phone;
  phoneCell.append(createClientCellLabel("Телефон"), phone);

  const statusCell = document.createElement("td");
  statusCell.className = "client-cell--status";
  statusCell.append(createClientCellLabel("Статус"), createStatusBadge(client.status));

  const dateCell = document.createElement("td");
  dateCell.className = "client-cell--date";
  const date = document.createElement("span");
  date.className = "client-cell__value";
  date.textContent = formatDate(client.created_at);
  dateCell.append(createClientCellLabel("Дата добавления"), date);

  const actionsCell = document.createElement("td");
  actionsCell.className = "client-cell--actions";
  const statusSelect = createStatusSelect(client);
  actionsCell.append(createClientCellLabel("Изменить статус"), statusSelect);

  row.append(nameCell, phoneCell, statusCell, dateCell, actionsCell);
  return row;
}

function createClientCellLabel(text) {
  const label = document.createElement("span");
  label.className = "client-cell__label";
  label.textContent = text;
  return label;
}

function createStatusBadge(status) {
  const badge = document.createElement("span");
  badge.className = `status-badge status-badge--${status}`;
  badge.textContent = getStatusLabel(status);
  return badge;
}

function createStatusSelect(client) {
  const select = document.createElement("select");
  select.className = "status-select";
  select.setAttribute("aria-label", `Изменить статус клиента ${client.name}`);
  select.dataset.clientId = String(client.id);

  STATUSES.forEach((status) => {
    const option = document.createElement("option");
    option.value = status.value;
    option.textContent = status.label;
    option.selected = status.value === client.status;
    select.appendChild(option);
  });

  select.addEventListener("change", updateClientStatus);
  return select;
}

function getStatusLabel(value) {
  return STATUSES.find((status) => status.value === value)?.label || value;
}

function formatDate(value) {
  if (!value) {
    return "-";
  }

  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function openClientModal() {
  state.lastFocusedElement = document.activeElement;
  hideFormError();
  elements.modal.hidden = false;
  document.body.style.overflow = "hidden";
  elements.nameInput.focus();
}

function closeClientModal() {
  elements.modal.hidden = true;
  document.body.style.overflow = "";
  hideFormError();
  elements.form.reset();
  elements.statusInput.value = "new";

  if (state.lastFocusedElement && typeof state.lastFocusedElement.focus === "function") {
    state.lastFocusedElement.focus();
  }
}

async function submitClientForm(event) {
  event.preventDefault();
  hideFormError();

  const payload = {
    name: elements.nameInput.value.trim(),
    phone: elements.phoneInput.value.trim(),
    status: elements.statusInput.value,
  };

  setFormSubmitting(true);

  try {
    const created = await requestJson("/api/clients", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    closeClientModal();
    await refreshDashboard();
    if (created.notification_preview && elements.notificationPreview) {
      renderDemoNotificationPreview(elements.notificationPreview, created.notification_preview);
      showToast("Клиент добавлен. Уведомления сформированы без отправки.");
    } else {
      showToast("Клиент добавлен");
    }
  } catch (error) {
    showFormError(error.message);
  } finally {
    setFormSubmitting(false);
  }
}

async function updateClientStatus(event) {
  const select = event.target;
  const clientId = Number(select.dataset.clientId);
  const previousClient = state.clients.find((client) => client.id === clientId);
  const previousStatus = previousClient?.status || "new";
  const nextStatus = select.value;

  select.disabled = true;

  try {
    const updatedClient = await requestJson(`/api/clients/${clientId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });

    state.clients = state.clients.map((client) => (client.id === clientId ? updatedClient : client));
    renderClients();
    await loadStats();
    showToast("Статус обновлен");
  } catch (error) {
    select.value = previousStatus;
    showToast(error.message, true);
  } finally {
    select.disabled = false;
  }
}

async function refreshDashboard() {
  await Promise.all([loadClients(), loadStats()]);
}

function setStatsLoading(isLoading) {
  if (isLoading) {
    elements.statsStatus.textContent = "Загрузка счетчиков...";
  }
}

function setClientsLoading(isLoading) {
  if (isLoading) {
    elements.clientsStatus.textContent = "Загрузка клиентов...";
    elements.tableWrap.hidden = true;
    elements.emptyState.hidden = true;
  }
}

function setFormSubmitting(isSubmitting) {
  elements.saveButton.disabled = isSubmitting;
  elements.saveButton.textContent = isSubmitting ? "Сохранение..." : "Сохранить";
}

function showError(container, textNode, message) {
  textNode.textContent = message;
  container.hidden = false;
}

function hideError(container) {
  container.hidden = true;
}

function showFormError(message) {
  elements.formError.textContent = message;
  elements.formError.hidden = false;
}

function hideFormError() {
  elements.formError.textContent = "";
  elements.formError.hidden = true;
}

function showToast(message, isError = false) {
  window.clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("toast--error", isError);
  elements.toast.hidden = false;

  state.toastTimer = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 3200);
}

function renderDemoNotificationPreview(container, channels) {
  container.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "Имитация уведомлений — реальные сообщения не отправлены";
  container.appendChild(heading);

  let count = 0;
  for (const channelName of ["telegram", "email"]) {
    const channel = channels?.[channelName];
    if (!channel?.enabled || !channel?.simulated || !channel?.preview) continue;
    count += 1;
    const card = document.createElement("article");
    card.className = "demo-preview__card";
    const title = document.createElement("h3");
    title.textContent = channelName === "telegram" ? "Telegram" : "Email";
    card.appendChild(title);
    const recipient = document.createElement("p");
    recipient.textContent = `Получатель: ${channel.preview.recipient || "—"}`;
    card.appendChild(recipient);
    if (channel.preview.subject) {
      const subject = document.createElement("p");
      subject.textContent = `Тема: ${channel.preview.subject}`;
      card.appendChild(subject);
    }
    const content = document.createElement("p");
    content.className = "demo-preview__text";
    content.textContent = channel.preview.text || "";
    card.appendChild(content);
    container.appendChild(card);
  }
  if (!count) {
    const empty = document.createElement("p");
    empty.textContent = "Включённые каналы отсутствуют; уведомления не формировались.";
    container.appendChild(empty);
  }
  container.hidden = false;
}

function initDashboard() {
  initElements();

  if (!elements.tableBody) {
    return;
  }

  initEventListeners();
  refreshDashboard();
}

document.addEventListener("DOMContentLoaded", initDashboard);


