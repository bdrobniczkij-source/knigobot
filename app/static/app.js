import {api, session} from "./api.js";
import {addMessage, byId, renderHistory, renderSessions, scrollToLatest, setupFontSize} from "./view.js";

let registering = false;
let busy = false;
let sessions = [];
const typingTime = 1000;

function setMode(mode) {
  registering = mode;
  byId("login-tab").setAttribute("aria-pressed", String(!mode));
  byId("reg-tab").setAttribute("aria-pressed", String(mode));
  byId("form-title").textContent = mode ? "Новый читатель" : "Вход в справочную";
  byId("submit-auth").textContent = mode ? "Создать аккаунт →" : "Войти →";
  byId("password").autocomplete = mode ? "new-password" : "current-password";
  byId("auth-error").textContent = "";
}

function signOut() {
  session.reset();
  sessions = [];
  byId("workspace").hidden = byId("logout").hidden = true;
  byId("entry").hidden = false;
  byId("reader").textContent = "";
  renderHistory([]);
  byId("session-list").replaceChildren();
  byId("auth-form").reset();
  byId("chat-error").textContent = "";
  setMode(false);
}

function lock(value) {
  busy = value;
  for (const element of document.querySelectorAll("main button, main input, #logout")) {
    element.disabled = busy;
  }
  byId("clear").disabled = busy || !byId("messages").childElementCount;
}

async function perform(action) {
  if (busy) return;
  lock(true);
  byId("auth-error").textContent = byId("chat-error").textContent = "";
  try {
    await action();
  } catch (error) {
    if (error.status === 401 && session.token) signOut();
    const target = byId("entry").hidden ? "chat-error" : "auth-error";
    byId(target).textContent = error.message;
  } finally {
    lock(false);
    if (action === sendForm && session.token) byId("message").focus();
  }
}

function showList() {
  renderSessions(sessions, session.active, id => {
    if (id !== session.active) perform(() => loadHistory(id));
  });
}

function showChat(id, messages) {
  session.save("active", id);
  renderHistory(messages);
  showList();
}

async function loadHistory(id) {
  const messages = await api("/chat/history/" + id);
  showChat(id, messages);
}

async function newChat() {
  const chat = await api("/chat/session", "POST");
  sessions.unshift({...chat, title: "Новый диалог"});
  showChat(chat.id, []);
}

async function enterChat() {
  sessions = await api("/chat/sessions");
  const current = sessions.find(item => item.id === session.active) || sessions[0];
  if (current) await loadHistory(current.id);
  else await newChat();
  byId("reader").textContent = session.reader;
  byId("entry").hidden = true;
  byId("logout").hidden = byId("workspace").hidden = false;
  // До показа чата браузер не знает высоту скрытой переписки.
  if (byId("messages").childElementCount) scrollToLatest();
  byId("session-list").querySelector('[aria-current="true"]')?.scrollIntoView({block: "nearest", inline: "nearest"});
}

async function authenticate() {
  const credentials = {username: byId("username").value.trim(), password: byId("password").value};
  if (!credentials.password.trim()) throw new Error("Пароль не может состоять из пробелов.");
  if (registering) {
    await api("/auth/register", "POST", credentials);
    setMode(false);
  }
  const auth = await api("/auth/login", "POST", credentials);
  session.save("token", auth.access_token);
  session.save("reader", credentials.username);
  byId("password").value = "";
  await enterChat();
}

async function send(rawText) {
  const text = rawText.trim();
  if (!text) throw new Error("Введите вопрос. Одних пробелов недостаточно.");
  if (text.length > 2000) throw new Error("Вопрос должен быть не длиннее 2000 символов.");

  const first = byId("messages").childElementCount === 0;
  byId("welcome").hidden = true;
  const pending = addMessage({sender: "user", text, created_at: new Date()});
  byId("message").value = "";
  byId("typing").hidden = false;
  scrollToLatest();
  try {
    // Запрос и пауза идут одновременно. Медленный запрос не получает лишнюю секунду.
    const [pair] = await Promise.all([
      api("/chat/message", "POST", {session_id: session.active, text}),
      new Promise(resolve => setTimeout(resolve, typingTime))
    ]);
    pending.remove();
    addMessage(pair.user);
    addMessage(pair.bot);
    if (first) {
      sessions.find(item => item.id === session.active).title = pair.user.text;
      showList();
    }
  } catch (error) {
    pending.remove();
    byId("message").value = rawText;
    byId("welcome").hidden = !first;
    throw error;
  } finally {
    byId("typing").hidden = true;
    if (byId("messages").childElementCount) scrollToLatest();
  }
}

function sendForm() {
  return send(byId("message").value);
}

async function clearChat() {
  await api("/chat/history/" + session.active, "DELETE");
  sessions.find(item => item.id === session.active).title = "Новый диалог";
  showChat(session.active, []);
}

byId("login-tab").onclick = () => setMode(false);
byId("reg-tab").onclick = () => setMode(true);
byId("logout").onclick = signOut;
byId("auth-form").onsubmit = event => {
  event.preventDefault();
  perform(authenticate);
};
byId("new-session").onclick = () => perform(newChat);
byId("message-form").onsubmit = event => {
  event.preventDefault();
  perform(sendForm);
};
for (const button of byId("suggestions").children) {
  button.onclick = () => perform(() => send(button.textContent));
}
const confirmation = byId("confirmation");
byId("clear").onclick = () => {
  confirmation.returnValue = "cancel";
  confirmation.showModal();
};
confirmation.onclose = () => {
  if (confirmation.returnValue === "clear") perform(clearChat);
};

setupFontSize();
if (session.token) perform(enterChat);
