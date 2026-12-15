export const byId = id => document.getElementById(id);

export function scrollToLatest() {
  const thread = byId("thread");
  thread.scrollTop = thread.scrollHeight;
}

export function addMessage(message) {
  const item = document.createElement("article");
  item.className = "msg " + message.sender;
  const label = document.createElement("small");
  const time = new Date(message.created_at).toLocaleTimeString("ru", {hour: "2-digit", minute: "2-digit"});
  label.textContent = (message.sender === "bot" ? "Помощник" : "Вы") + " · " + time;
  const text = document.createElement("p");
  text.textContent = message.text;
  item.append(label, text);
  byId("messages").append(item);
  return item;
}

export function renderHistory(messages) {
  byId("messages").replaceChildren();
  byId("welcome").hidden = messages.length > 0;
  byId("message").value = "";
  messages.forEach(addMessage);
  byId("thread").scrollTop = messages.length ? byId("thread").scrollHeight : 0;
}

export function renderSessions(sessions, active, select) {
  const list = byId("session-list");
  list.replaceChildren();
  for (const session of sessions) {
    const button = document.createElement("button");
    button.textContent = button.title = session.title;
    button.dataset.id = session.id;
    button.setAttribute("aria-current", String(session.id === active));
    button.onclick = () => select(session.id);
    list.append(button);
  }
  list.querySelector('[aria-current="true"]')?.scrollIntoView({block: "nearest", inline: "nearest"});
}

// Общая настройка браузера. Пароль, токен и тексты сюда не попадают.
export function setupFontSize() {
  const button = byId("font-size");
  const key = "knigobot.largeText";
  function apply(large) {
    byId("thread").classList.toggle("large", large);
    button.setAttribute("aria-pressed", String(large));
  }
  try {
    apply(localStorage.getItem(key) === "true");
  } catch {
    apply(false);
  }
  button.onclick = () => {
    const large = button.getAttribute("aria-pressed") !== "true";
    apply(large);
    try {
      localStorage.setItem(key, String(large));
    } catch {
      // Настройка продолжает работать, если сохранение запрещено браузером.
    }
    if (byId("messages").childElementCount) scrollToLatest();
  };
}
