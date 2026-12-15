// JWT и текущий диалог живут в пределах вкладки.
export const session = {
  token: sessionStorage.getItem("token"),
  reader: sessionStorage.getItem("reader"),
  active: sessionStorage.getItem("active"),

  save(key, value) {
    this[key] = value;
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  },

  reset() {
    for (const key of ["token", "reader", "active"]) this.save(key, null);
  }
};

export async function api(path, method = "GET", data) {
  const headers = {};
  if (data) headers["Content-Type"] = "application/json";
  if (session.token) headers.Authorization = "Bearer " + session.token;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(path, {
      method, headers, signal: controller.signal, body: JSON.stringify(data), cache: "no-store"
    });
    if (response.status === 204) return;
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const detail = typeof body.detail === "string" ? body.detail :
        response.status === 422 ? "Проверьте длину и формат введённых данных." :
        "Не удалось выполнить запрос. Повторите попытку позже.";
      const error = new Error(detail);
      error.status = response.status;
      throw error;
    }
    return await response.json();
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Сервер долго не отвечает. Обновите страницу для проверки истории.");
    if (error instanceof TypeError) throw new Error("Сервер недоступен. Проверьте подключение и запуск приложения.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
