from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select

from app.api.auth import Db, current_user
from app.models import ChatSession, Message, User
from app.schemas import Exchange, MessageIn, MessageOut, SessionItem, SessionOut
from app.services.bot import reply

router = APIRouter(prefix="/chat", tags=["Диалоги"])
Reader = Annotated[User, Depends(current_user)]


async def owned_session(session_id: UUID, reader: User, db: Db) -> ChatSession:
    query = select(ChatSession).where(ChatSession.id == str(session_id), ChatSession.user_id == reader.id)
    session = await db.scalar(query)
    if session is None:
        raise HTTPException(404, "Диалог не найден.")
    return session


@router.post("/session", response_model=SessionOut, status_code=201, summary="Начать диалог")
async def new_session(db: Db, reader: Reader) -> ChatSession:
    session = ChatSession(user_id=reader.id)
    db.add(session)
    await db.commit()
    return session


@router.get("/sessions", summary="Показать мои диалоги")
async def list_sessions(db: Db, reader: Reader) -> list[SessionItem]:
    first_question = (select(Message.text).where(Message.session_id == ChatSession.id, Message.sender == "user")
                      .order_by(Message.id).limit(1).scalar_subquery())
    query = (select(ChatSession, first_question).where(ChatSession.user_id == reader.id)
             .order_by(ChatSession.created_at.desc(), ChatSession.id))
    return [SessionItem(id=session.id, created_at=session.created_at, title=question or "Новый диалог")
            for session, question in (await db.execute(query)).all()]


@router.post("/message", summary="Отправить вопрос и получить ответ")
async def post_message(body: MessageIn, db: Db, reader: Reader) -> Exchange:
    session = await owned_session(body.session_id, reader, db)
    question = Message(session_id=session.id, sender="user", text=body.text)
    answer = Message(session_id=session.id, sender="bot", text=reply(body.text))
    db.add_all([question, answer])
    await db.commit()
    return Exchange(user=MessageOut.model_validate(question), bot=MessageOut.model_validate(answer))


@router.get("/history/{session_id}", response_model=list[MessageOut], summary="Прочитать историю")
async def history(session_id: UUID, db: Db, reader: Reader) -> list[Message]:
    session = await owned_session(session_id, reader, db)
    query = select(Message).where(Message.session_id == session.id).order_by(Message.id)
    return list(await db.scalars(query))


@router.delete("/history/{session_id}", status_code=204, response_model=None, summary="Очистить текущий диалог")
async def clear_history(session_id: UUID, db: Db, reader: Reader) -> None:
    """Удаляет все реплики только в выбранном диалоге. Сам диалог остаётся."""
    session = await owned_session(session_id, reader, db)
    await db.execute(delete(Message).where(Message.session_id == session.id))
    await db.commit()
