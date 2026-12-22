const settingsState = {
  toastTimer: null,
};

const settingsElements = {};

function initNotificationSettingsElements() {
  settingsElements.form = document.getElementById("notification-settings-form");
  settingsElements.telegramEnabled = document.getElementById("telegram-enabled");
  settingsElements.telegramChatId = document.getElementById("telegram-chat-id");
  settingsElements.emailEnabled = document.getElementById("email-enabled");
  settingsElements.emailTo = document.getElementById("email-to");
  settingsElements.saveButton = document.getElementById("save-settings-button");
  settingsElements.testButton = document.getElementById("test-settings-button");
  settingsElements.formError = document.getElementById("settings-form-error");
  settingsElements.loadStatus = document.getElementById("settings-load-status");
  settingsElements.loadError = document.getElementById("settings-load-error");
  settingsElements.loadErrorText = document.getElementById("settings-load-error-text");
  settingsElements.retryButton = document.getElementById("retry-settings");
  settingsElements.toast = document.getElementById("toast");
  settingsElements.preview = document.getElementById("test-notification-preview");
}

function initNotificationSettingsEvents() {
  settingsElements.telegramEnabled.addEventListener("change", toggleTelegramFields);
  settingsElements.emailEnabled.addEventListener("change", toggleEmailFields);
  settingsElements.form.addEventListener("submit", saveNotificationSettings);
  settingsElements.testButton.addEventListener("click", testNotificationSettings);
  settingsElements.retryButton.addEventListener("click", loadNotificationSettings);
}

async function settingsRequestJson(url, options = {}) {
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
    const error = new Error(extractSettingsApiError(data, response.status));
    error.status = response.status;
    throw error;
  }

  return data;
}

function extractSettingsApiError(data, status) {
  if (Array.isArray(data?.detail)) {
    return data.detail.map(formatSettingsValidationError).join(" ");
  }

  if (typeof data?.detail === "string") {
    return data.detail;
  }

  if (status === 422) {
    return "Проверьте обязательные поля и формат данных.";
  }

  return "Не удалось выполнить запрос. Попробуйте еще раз.";
}

function formatSettingsValidationError(item) {
  const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
  const messages = {
    telegram_chat_id: "Укажите Telegram Chat ID, если Telegram-уведомления включены",
    email_to: "Укажите корректный email получателя",
  };

  if (field && messages[field]) {
    return messages[field];
  }

  return (item.msg || "Проверьте введенные данные.").replace(/^Value error,\s*/i, "");
}

async function loadNotificationSettings() {
  clearFormError();
  clearFieldErrors();
  settingsElements.loadStatus.textContent = "Загрузка настроек...";
  settingsElements.loadError.hidden = true;
  settingsElements.retryButton.hidden = true;
  setFormDisabled(true);

  try {
    const settings = await settingsRequestJson("/api/settings/notifications");
    renderNotificationSettings(settings);
    settingsElements.loadStatus.textContent = "Настройки загружены";
  } catch (error) {
    settingsElements.loadStatus.textContent = "Ошибка загрузки настроек";
    settingsElements.loadErrorText.textContent = error.message;
    settingsElements.loadError.hidden = false;
    settingsElements.retryButton.hidden = false;
  } finally {
    setFormDisabled(false);
    toggleTelegramFields();
    toggleEmailFields();
  }
}

function renderNotificationSettings(settings) {
  settingsElements.telegramEnabled.checked = Boolean(settings.telegram_enabled);
  settingsElements.telegramChatId.value = settings.telegram_chat_id || "";
  settingsElements.emailEnabled.checked = Boolean(settings.email_enabled);
  settingsElements.emailTo.value = settings.email_to || "";
  toggleTelegramFields();
  toggleEmailFields();
}

function toggleTelegramFields() {
  const enabled = settingsElements.telegramEnabled.checked;
  settingsElements.telegramChatId.disabled = !enabled;
  settingsElements.telegramChatId.required = enabled;
  if (!enabled) {
    settingsElements.telegramChatId.value = "";
    settingsElements.telegramChatId.classList.remove("field--invalid");
  }
}

function toggleEmailFields() {
  const enabled = settingsElements.emailEnabled.checked;
  settingsElements.emailTo.disabled = !enabled;
  settingsElements.emailTo.required = enabled;
  if (!enabled) {
    settingsElements.emailTo.value = "";
    settingsElements.emailTo.classList.remove("field--invalid");
  }
}

function collectSettingsPayload() {
  return {
    telegram_enabled: settingsElements.telegramEnabled.checked,
    email_enabled: settingsElements.emailEnabled.checked,
    telegram_chat_id: settingsElements.telegramEnabled.checked ? settingsElements.telegramChatId.value.trim() || null : null,
    email_to: settingsElements.emailEnabled.checked ? settingsElements.emailTo.value.trim() || null : null,
  };
}

async function saveNotificationSettings(event) {
  event?.preventDefault();
  return persistNotificationSettings({ showSuccess: true });
}

async function persistNotificationSettings({ showSuccess }) {
  clearFormError();
  clearFieldErrors();

  if (!validateClientSideSettings()) {
    return null;
  }

  setButtonLoading(settingsElements.saveButton, true, "Сохранение...");

  try {
    const settings = await settingsRequestJson("/api/settings/notifications", {
      method: "PUT",
      body: JSON.stringify(collectSettingsPayload()),
    });
    renderNotificationSettings(settings);
    if (showSuccess) {
      showToast("Настройки сохранены");
    }
    return settings;
  } catch (error) {
    markInvalidFieldsFromMessage(error.message);
    displayFormError(error.message);
    return null;
  } finally {
    setButtonLoading(settingsElements.saveButton, false, "Сохранить настройки");
  }
}

async function testNotificationSettings() {
  clearFormError();
  clearFieldErrors();
  setButtonLoading(settingsElements.testButton, true, "Отправка...");

  try {
    const saved = await persistNotificationSettings({ showSuccess: false });
    if (!saved) {
      return;
    }

    const result = await settingsRequestJson("/api/settings/notifications/test", { method: "POST" });
    if (settingsElements.preview) {
      renderDemoNotificationPreview(settingsElements.preview, result.channels);
      showToast("Тестовое уведомление сформировано без отправки");
      return;
    }
    const message = formatTestNotificationResult(result.channels);
    if (isAnyNotificationSent(result.channels)) {
      showToast(message);
    } else {
      displayFormError(message);
    }
  } catch (error) {
    if (error.status === 400) {
      displayFormError("Включите хотя бы один канал уведомлений");
    } else {
      displayFormError(error.message);
    }
  } finally {
    setButtonLoading(settingsElements.testButton, false, "Отправить тестовое уведомление");
  }
}

function formatTestNotificationResult(channels) {
  const telegram = channels?.telegram;
  const email = channels?.email;

  if (telegram?.success && email?.success) {
    return "Тестовые уведомления успешно отправлены";
  }

  if (telegram?.success && email?.enabled && !email?.success) {
    return "Telegram: отправлено. Email: ошибка отправки";
  }

  if (email?.success && telegram?.enabled && !telegram?.success) {
    return "Email: отправлено. Telegram: ошибка отправки";
  }

  if (telegram?.success) {
    return "Telegram: отправлено";
  }

  if (email?.success) {
    return "Email: отправлено";
  }

  return "Не удалось отправить уведомления. Проверьте настройки каналов";
}

function isAnyNotificationSent(channels) {
  return Boolean(channels?.telegram?.success || channels?.email?.success);
}

function validateClientSideSettings() {
  if (settingsElements.telegramEnabled.checked && !settingsElements.telegramChatId.value.trim()) {
    settingsElements.telegramChatId.classList.add("field--invalid");
    displayFormError("Укажите Telegram Chat ID, если Telegram-уведомления включены");
    return false;
  }

  if (settingsElements.emailEnabled.checked && !settingsElements.emailTo.checkValidity()) {
    settingsElements.emailTo.classList.add("field--invalid");
    displayFormError("Укажите корректный email получателя");
    return false;
  }

  return true;
}

function markInvalidFieldsFromMessage(message) {
  if (message.includes("Telegram")) {
    settingsElements.telegramChatId.classList.add("field--invalid");
  }
  if (message.toLowerCase().includes("email")) {
    settingsElements.emailTo.classList.add("field--invalid");
  }
}

function clearFieldErrors() {
  settingsElements.telegramChatId.classList.remove("field--invalid");
  settingsElements.emailTo.classList.remove("field--invalid");
}

function displayFormError(message) {
  settingsElements.formError.textContent = message;
  settingsElements.formError.hidden = false;
}

function clearFormError() {
  settingsElements.formError.textContent = "";
  settingsElements.formError.hidden = true;
}

function setFormDisabled(disabled) {
  settingsElements.saveButton.disabled = disabled;
  settingsElements.testButton.disabled = disabled;
  settingsElements.telegramEnabled.disabled = disabled;
  settingsElements.emailEnabled.disabled = disabled;
}

function setButtonLoading(button, loading, loadingText) {
  if (loading) {
    button.dataset.defaultText = button.textContent;
    button.textContent = loadingText;
    button.disabled = true;
    return;
  }

  button.textContent = button.dataset.defaultText || button.textContent;
  button.disabled = false;
}

function showToast(message, isError = false) {
  window.clearTimeout(settingsState.toastTimer);
  settingsElements.toast.textContent = message;
  settingsElements.toast.classList.toggle("toast--error", isError);
  settingsElements.toast.hidden = false;

  settingsState.toastTimer = window.setTimeout(() => {
    settingsElements.toast.hidden = true;
  }, 3600);
}

function initNotificationSettingsPage() {
  initNotificationSettingsElements();
  if (!settingsElements.form) {
    return;
  }

  initNotificationSettingsEvents();
  loadNotificationSettings();
}

document.addEventListener("DOMContentLoaded", initNotificationSettingsPage);

