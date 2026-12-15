from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.database import get_db
from app.models import User
from app.schemas import Credentials, TokenOut, UserOut
from app.services.security import hash_password, issue_token, matches, signing_key

router = APIRouter(prefix="/auth", tags=["Учётная запись"])
Db = Annotated[AsyncSession, Depends(get_db)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


async def current_user(db: Db, bearer: Bearer) -> User:
    error = unauthorized("Войдите в аккаунт ещё раз.")
    if bearer is None:
        raise error
    try:
        data = jwt.decode(bearer.credentials, signing_key(), algorithms=["HS256"],
                          options={"require": ["sub", "exp", "iat"]})
        uid = int(data["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise error
    user = await db.get(User, uid)
    if user is None:
        raise error
    return user


@router.post("/register", response_model=UserOut, status_code=201, summary="Зарегистрироваться")
async def register(body: Credentials, db: Db) -> User:
    user = User(username=body.username.casefold(),
                password_hash=await run_in_threadpool(hash_password, body.password))
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Это имя уже занято.")
    return user


@router.post("/login", summary="Получить токен")
async def login(body: Credentials, db: Db) -> TokenOut:
    user = await db.scalar(select(User).where(User.username == body.username.casefold()))
    if user is None or not await run_in_threadpool(matches, body.password, user.password_hash):
        raise unauthorized("Проверьте имя и пароль.")
    return TokenOut(access_token=issue_token(user.id))
