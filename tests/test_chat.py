from uuid import UUID, uuid4

from app.services.bot import FALLBACK


def create_chat(client, headers):
    result = client.post("/chat/session", headers=headers)
    assert result.status_code == 201
    return result.json()["id"]


def test_new_session_is_empty(client, account):
    headers = account("читатель")
    sid = create_chat(client, headers)
    assert str(UUID(sid)) == sid
    assert client.get(f"/chat/history/{sid}", headers=headers).json() == []
    sessions = client.get("/chat/sessions", headers=headers).json()
    assert [s["id"] for s in sessions] == [sid]


def test_both_messages_are_saved(client, account):
    headers = account("читатель")
    sid = create_chat(client, headers)
    result = client.post("/chat/message", headers=headers,
                         json={"session_id": sid, "text": "  Как продлить книгу?  "})
    assert result.status_code == 200
    pair = result.json()
    assert pair["user"]["text"] == "Как продлить книгу?"
    assert "14 дней" in pair["bot"]["text"]
    history = client.get(f"/chat/history/{sid}", headers=headers).json()
    assert history == [pair["user"], pair["bot"]]
    assert [msg["sender"] for msg in history] == ["user", "bot"]


def test_history_order_and_session_boundaries(client, account):
    headers = account("читатель")
    first = create_chat(client, headers)
    second = create_chat(client, headers)
    for question in ["Как получить билет?", "Какой сегодня ветер?"]:
        client.post("/chat/message", headers=headers, json={"session_id": first, "text": question}).raise_for_status()
    history = client.get(f"/chat/history/{first}", headers=headers).json()
    assert len(history) == 4
    assert [msg["sender"] for msg in history] == ["user", "bot", "user", "bot"]
    assert history[2]["text"] == "Какой сегодня ветер?"
    assert history[3]["text"] == FALLBACK
    assert client.get(f"/chat/history/{second}", headers=headers).json() == []


def test_ownership_and_token_required(client, account):
    owner = account("читатель")
    other = account("гость")
    sid = create_chat(client, owner)
    assert client.get(f"/chat/history/{sid}").status_code == 401
    assert client.get("/chat/sessions", headers=other).json() == []
    assert client.get(f"/chat/history/{sid}", headers=other).status_code == 404
    assert client.post("/chat/message", headers=other, json={"session_id": sid, "text": "Привет"}).status_code == 404


def test_rejected_messages_leave_history_empty(client, account):
    headers = account("читатель")
    sid = create_chat(client, headers)
    for text in ["   ", "а" * 2001]:
        assert client.post("/chat/message", headers=headers, json={"session_id": sid, "text": text}).status_code == 422
    assert client.get("/chat/history/ошибка", headers=headers).status_code == 422
    assert client.get(f"/chat/history/{uuid4()}", headers=headers).status_code == 404
    assert client.get(f"/chat/history/{sid}", headers=headers).json() == []


def test_registration_and_login_errors(client, account):
    account("читатель")
    wrong = {"username": "ЧИТАТЕЛЬ", "password": "wrong-password"}
    assert client.post("/auth/register", json=wrong).status_code == 409
    assert client.post("/auth/login", json=wrong).status_code == 401
    assert client.post("/chat/session", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_clear_only_selected_history(client, account):
    owner = account("читатель")
    other = account("гость")
    first = create_chat(client, owner)
    second = create_chat(client, owner)
    for sid in (first, second):
        client.post("/chat/message", headers=owner,
                    json={"session_id": sid, "text": "Расписание"}).raise_for_status()
    path = f"/chat/history/{first}"
    assert client.delete(path).status_code == 401
    assert client.delete(path, headers=other).status_code == 404
    assert len(client.get(path, headers=owner).json()) == 2
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(path, headers=owner).json() == []
    assert len(client.get(f"/chat/history/{second}", headers=owner).json()) == 2
    assert client.delete(path, headers=owner).status_code == 204
    client.post("/chat/message", headers=owner,
                json={"session_id": first, "text": "Привет"}).raise_for_status()
    assert len(client.get(path, headers=owner).json()) == 2


def test_invalid_credentials_do_not_echo_password(client):
    for password in ("abc123", " " * 8, "q" * 129):
        response = client.post("/auth/register", json={"username": "demo", "password": password})
        assert response.status_code == 422
        assert "input" not in response.json()["detail"][0]
    assert client.post("/auth/login", json={"username": "demo"}).status_code == 422


def test_expired_token(client, account):
    import os
    import time
    import jwt

    account("читатель")
    now = int(time.time())
    token = jwt.encode({"sub": "1", "iat": now - 100, "exp": now - 10},
                       os.environ["JWT_SECRET"], algorithm="HS256")
    response = client.get("/chat/sessions", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_bot_rules():
    from app.services.bot import reply
    assert "14 дней" in reply("НА сколько   времени можно взять книгу?")
    assert "09:00" in reply("Во сколько открывается библиотека?")
    assert "заблокировать" in reply("Потерял читательский билет")
    assert reply("Сколько звёзд на небе?") == FALLBACK
